from datetime import date, datetime, time, timedelta
from math import ceil
import csv
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import DatabaseError
from django.core.files.storage import default_storage
from django.core.paginator import Paginator
from django.db import connection, transaction
from django.db.models import Avg, Count, Max, Min, Q
from django.db.models.functions import TruncDate
from django.http import Http404, HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from core.models import (OTP, PlatformAdministrator, PlatformAdministratorAudit, PlatformAuditEvent,
    PlatformErrorEvent, PlatformIncident, PlatformRequestMetric, PlatformSecurityEvent, PlatformSecurityReview,
    TeamAudit, TeamLoginAttempt)
from core.roles import is_platform_administrator
from core.audit import record_platform_audit
from core.privacy import safe_account_label


def _platform_required(view):
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("accounts:team_login")
        if not is_platform_administrator(request.user):
            return HttpResponseForbidden("System Administrator access is required.")
        return view(request, *args, **kwargs)
    wrapped.__name__ = view.__name__
    wrapped.__doc__ = view.__doc__
    return wrapped


@require_GET
@_platform_required
def dashboard(request):
    User = get_user_model()
    checks = _health_checks()
    db_available = checks[0][1] == "Available"
    active_accounts = User.objects.filter(is_active=True).count()
    active_privileged = User.objects.filter(is_active=True).filter(
        Q(is_staff=True) | Q(is_superuser=True) | Q(platform_administrator__is_active=True)).count()
    active_system_admins = PlatformAdministrator.objects.filter(is_active=True, user__is_active=True).count()
    since = timezone.now() - timedelta(hours=24)
    failed_logins = TeamLoginAttempt.objects.filter(created_at__gte=since).count()
    attention = []
    if failed_logins:
        latest_failure = TeamLoginAttempt.objects.filter(created_at__gte=since).order_by("-created_at").first()
        attention.append({"title": f"{failed_logins} failed staff sign-in attempt{'s' if failed_logins != 1 else ''}",
            "detail": "Review recent authentication activity.", "status": "Review", "when": latest_failure.created_at,
            "when_label": "",
            "url": "platformadmin:security"})
    for name, status, detail in checks:
        if status in {"Unknown", "Unavailable"}:
            target = "platformadmin:recovery" if name == "Backups" else "platformadmin:health"
            attention.append({"title": f"{name}: {status.lower()}", "detail": detail,
                "status": "Not configured" if status == "Unknown" else "Unavailable",
                "when": None, "when_label": "Current configuration", "url": target})
    activity = []
    account_relations = ("actor__team_member", "actor__platform_administrator",
        "subject__team_member", "subject__platform_administrator")
    for event in PlatformAdministratorAudit.objects.select_related("actor", "subject", *account_relations)[:12]:
        activity.append({"summary": f"System Administrator access {event.get_action_display().lower()}",
            "subject": safe_account_label(event.subject) if event.subject_id else "Account unavailable",
            "actor": safe_account_label(event.actor) if event.actor_id else "Actor unavailable",
            "when": event.created_at, "url": "platformadmin:audit"})
    for event in TeamAudit.objects.select_related("actor", "subject", *account_relations)[:12]:
        activity.append({"summary": f"{event.action.replace('_', ' ').title()} recorded",
            "subject": safe_account_label(event.subject) if event.subject_id else "Organisation configuration",
            "actor": safe_account_label(event.actor) if event.actor_id else "Actor unavailable",
            "when": event.created_at, "url": "platformadmin:audit"})
    activity.sort(key=lambda item: item["when"], reverse=True)
    return render(request, "platformadmin/dashboard.html", {
        "active_system_admins": active_system_admins,
        "recent_events": activity[:6], "active_accounts": active_accounts,
        "active_privileged_accounts": active_privileged,
        "failed_logins": failed_logins, "health_status": "Healthy" if db_available else "Review required",
        "health_description": "Database check passed" if db_available else "Database connectivity needs investigation",
        "attention": attention[:6], "checks": checks,
    })


def _health_checks():
    checks = []
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        checks.append(("Application database", "Available", "Read-only connectivity check passed during this request."))
    except Exception:
        checks.append(("Application database", "Unavailable", "The database health check failed."))
    try:
        default_storage.exists("platform-health-check")
        checks.append(("Configured file storage", "Responding", "Storage backend responded to a read-only check."))
    except Exception:
        checks.append(("Configured file storage", "Unavailable", "The storage health check failed."))
    telemetry_state, telemetry_note, last_observed = _telemetry_state()
    if last_observed:
        telemetry_note += " Latest sample: " + timezone.localtime(last_observed).strftime("%Y-%m-%d %H:%M:%S %Z") + "."
    checks.extend([
        ("Request measurements", telemetry_state, telemetry_note),
        ("Background jobs", "Unknown", "No background-job monitor is configured."),
        ("Backups", "Unknown", "No backup provider or verified backup evidence is configured."),
        ("Host uptime", "Unknown", "No host-level uptime source is configured."),
    ])
    return checks


def _telemetry_state():
    try:
        last = PlatformRequestMetric.objects.aggregate(value=Max("created_at"))["value"]
    except DatabaseError:
        return "Unavailable", "The request-measurement store could not be read.", None
    if not getattr(settings, "PLATFORM_TELEMETRY_ENABLED", True):
        return "Unavailable", "Privacy-safe request collection is disabled by configuration.", last
    if last is None:
        return "Insufficient data", "Collection is enabled; no request samples have been recorded yet.", None
    if last < timezone.now() - timedelta(seconds=60):
        return "Stale", "Samples exist, but the newest observation is older than 60 seconds.", last
    return "Available", "Privacy-safe request samples are being recorded.", last


def _monitoring_window(request):
    period = request.GET.get("period", "24h")
    intervals = {"24h": timedelta(hours=24), "7d": timedelta(days=7), "30d": timedelta(days=30)}
    if period not in intervals:
        period = "24h"
    end = timezone.now()
    return period, end - intervals[period], end


def _sample_percentile(ordered_values, count, fraction):
    if not count:
        return None
    if fraction == .5 and count % 2 == 0:
        return round((ordered_values[count // 2 - 1] + ordered_values[count // 2]) / 2, 1)
    index = max(0, ceil(fraction * count) - 1)
    return ordered_values[index]


def _request_daily_series(queryset, start, end):
    now_local = timezone.localtime(end)
    if (end - start) <= timedelta(days=1):
        bucket_end = now_local.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        boundaries = [(bucket_end - timedelta(hours=24-index), bucket_end - timedelta(hours=23-index),
            (bucket_end - timedelta(hours=24-index)).strftime("%H:%M")) for index in range(24)]
    else:
        first = timezone.localtime(start).date()
        last = now_local.date()
        boundaries = []
        for offset in range((last-first).days + 1):
            day = first + timedelta(days=offset)
            lower = timezone.make_aware(datetime.combine(day, time.min))
            boundaries.append((lower, lower + timedelta(days=1), day.strftime("%d %b")))
    rows = []
    for lower, upper, label in boundaries:
        bucket = queryset.filter(created_at__gte=max(lower, start), created_at__lt=min(upper, end))
        count = bucket.count()
        errors = bucket.filter(status_code__gte=500, status_code__lte=599).count()
        values = bucket.order_by("duration_ms").values_list("duration_ms", flat=True)
        p50 = _sample_percentile(values, count, .5) if count else None
        p95 = _sample_percentile(values, count, .95) if count else None
        rows.append({"label": label, "count": count, "errors": errors, "p50": p50, "p95": p95,
            "error_rate": round(errors * 100 / count, 2) if count else None})
    max_count = max((item["count"] for item in rows), default=0)
    max_latency = max((item["p95"] or 0 for item in rows), default=0)
    for item in rows:
        item["volume_height"] = round(item["count"] * 100 / max_count) if max_count else 0
        item["p50_height"] = round((item["p50"] or 0) * 100 / max_latency) if max_latency else 0
        item["p95_height"] = round((item["p95"] or 0) * 100 / max_latency) if max_latency else 0
        item["error_height"] = round(item["error_rate"] or 0)
    return rows


def _error_daily_series(queryset, start, end):
    counts = {row["day"]: row["total"] for row in queryset.annotate(day=TruncDate("created_at"))
        .values("day").order_by().annotate(total=Count("pk"))}
    first, last = timezone.localtime(start).date(), timezone.localtime(end).date()
    result = []
    for offset in range((last-first).days + 1):
        day = first + timedelta(days=offset)
        result.append({"date": day.isoformat(), "label": day.strftime("%d %b"), "count": counts.get(day, 0)})
    maximum = max((item["count"] for item in result), default=0)
    for item in result:
        item["height"] = round(item["count"] * 100 / maximum) if maximum else 0
    return result


@require_GET
@_platform_required
def health(request):
    checks = _health_checks()
    telemetry_state, telemetry_note, last_observed = _telemetry_state()
    coverage = [
        ("Request performance", telemetry_state, telemetry_note),
        ("Application errors", telemetry_state, "Sanitised route, status and exception-category samples; no messages or traces."),
        ("Security activity", "Available", "Aggregated staff login-attempt and resident OTP challenge records."),
        ("Administrative audit", "Available", "Append-oriented platform, access and account/organisation records."),
        ("Recovery evidence", "Unknown", "Operator-recorded evidence is not a connected backup provider or verified restore process."),
    ]
    coverage_total = len(coverage)
    coverage_summary = []
    for status, label in (("Available", "Connected"), ("Stale", "Stale"),
        ("Insufficient data", "Insufficient data"), ("Unavailable", "Unavailable"), ("Unknown", "Unknown")):
        count = sum(1 for _name, value, _detail in coverage if value == status)
        coverage_summary.append({"label": label, "count": count,
            "width": round(count * 100 / coverage_total) if coverage_total else 0,
            "state": status.lower()})
    return render(request, "platformadmin/health.html", {"checks": checks, "coverage": coverage,
        "checked_at": timezone.now(), "last_observed": last_observed,
        "coverage_summary": coverage_summary,
        "coverage_total": coverage_total})


@require_GET
@_platform_required
def performance(request):
    period = request.GET.get("period", "24h")
    durations = {"24h": timedelta(hours=24), "7d": timedelta(days=7), "30d": timedelta(days=30)}
    if period not in durations:
        period = "24h"
    end = timezone.now()
    start = end - durations[period]
    samples = PlatformRequestMetric.objects.filter(created_at__gte=start, created_at__lt=end)
    routes = sorted(set(samples.values_list("route_id", flat=True).distinct()))
    route_filter = request.GET.get("route", "")
    if route_filter in routes:
        samples = samples.filter(route_id=route_filter)
    else:
        route_filter = ""
    count = samples.count()
    errors = samples.filter(status_code__gte=500, status_code__lte=599).count()
    last_observed = samples.aggregate(value=Max("created_at"))["value"]
    duration_values = samples.order_by("duration_ms").values_list("duration_ms", flat=True)
    if count:
        p50 = _sample_percentile(duration_values, count, .50)
        p95 = _sample_percentile(duration_values, count, .95)
        error_rate = round(errors * 100 / count, 2)
    else:
        p50 = p95 = error_rate = None
    route_rows = list(samples.values("route_id").annotate(request_count=Count("pk"),
        server_errors=Count("pk", filter=Q(status_code__gte=500, status_code__lte=599)),
        mean_ms=Avg("duration_ms"), latest=Max("created_at")).order_by("-mean_ms", "route_id")[:25])
    route_ids = [row["route_id"] for row in route_rows]
    route_durations = {route_id: [] for route_id in route_ids}
    for route_id, duration in samples.filter(route_id__in=route_ids).order_by(
            "route_id", "duration_ms").values_list("route_id", "duration_ms").iterator(chunk_size=2000):
        route_durations[route_id].append(duration)
    for row in route_rows:
        durations = route_durations[row["route_id"]]
        row["p50_ms"] = _sample_percentile(durations, len(durations), .5)
        row["p95_ms"] = _sample_percentile(durations, len(durations), .95)
        row["mean_ms"] = round(row["mean_ms"], 1)
        row["freshness"] = "Fresh" if row["latest"] and row["latest"] >= end - timedelta(seconds=60) else "Stale"
    daily = _request_daily_series(samples, start, end)
    source_state = "Insufficient data" if not count else "Recorded samples"
    freshness = "Unknown" if last_observed is None else (
        "Fresh" if last_observed >= end - timedelta(seconds=60) else "Stale")
    collection_state = "Enabled" if getattr(settings, "PLATFORM_TELEMETRY_ENABLED", True) else "Unavailable"
    return render(request, "platformadmin/performance.html", {
        "period": period, "period_start": start, "period_end": end, "route_filter": route_filter,
        "routes": routes, "sample_count": count, "error_count": errors, "error_rate": error_rate,
        "p50": p50, "p95": p95, "last_observed": last_observed, "freshness": freshness,
        "source_state": source_state, "collection_state": collection_state,
        "route_rows": route_rows, "daily": daily,
        "has_samples": bool(count), "unit": "milliseconds", "source": "PlatformRequestMetric",
    })


@require_GET
@_platform_required
def application_errors(request):
    period, start, end = _monitoring_window(request)
    query = request.GET.get("q", "").strip()[:100]
    errors = PlatformErrorEvent.objects.filter(created_at__gte=start, created_at__lt=end)
    if query:
        errors = errors.filter(Q(route_id__icontains=query) | Q(exception_type__icontains=query))
    grouped = list(errors.values("fingerprint", "route_id", "exception_type", "status_code").annotate(
        occurrences=Count("pk"), first_seen=Min("created_at"), last_seen=Max("created_at")
    ).order_by("-last_seen", "route_id")[:100])
    telemetry_enabled = getattr(settings, "PLATFORM_TELEMETRY_ENABLED", True)
    daily = _error_daily_series(errors, start, end)
    occurrence_count = errors.count()
    source_state = "Enabled" if telemetry_enabled else "Unavailable · collection disabled"
    return render(request, "platformadmin/application_errors.html", {
        "period": period, "period_start": start, "period_end": end, "query": query,
        "issues": grouped, "daily": daily,
        "event_count": occurrence_count if occurrence_count or telemetry_enabled else None,
        "source_state": source_state,
        "has_errors": bool(grouped), "last_observed": errors.aggregate(value=Max("created_at"))["value"],
        "freshness": "Unknown" if not grouped else "Fresh" if grouped[0]["last_seen"] >= timezone.now()-timedelta(seconds=60) else "Stale",
    })


@require_http_methods(["GET", "POST"])
@_platform_required
def incidents(request):
    from .forms import PlatformIncidentForm
    form = PlatformIncidentForm(request.POST if request.method == "POST" else None)
    if request.method == "POST":
        instance = None
        if request.POST.get("action") == "update_incident":
            instance = get_object_or_404(PlatformIncident, pk=request.POST.get("incident_id"))
            form = PlatformIncidentForm(request.POST, instance=instance)
        if request.POST.get("action") in {"create_incident", "update_incident"} and form.is_valid():
            with transaction.atomic():
                incident = form.save(commit=False)
                if instance is None:
                    incident.created_by = request.user
                incident.updated_by = request.user
                if incident.status in {"resolved", "closed"}:
                    incident.resolved_at = incident.resolved_at or timezone.now()
                else:
                    incident.resolved_at = None
                incident.save()
                record_platform_audit(actor=request.user, category="security",
                    action="incident_created" if instance is None else "incident_updated", outcome="success",
                    resource_type="security_incident", summary="Security incident assessment recorded by an administrator.")
            return redirect("platformadmin:incidents")
    incidents = PlatformIncident.objects.select_related("created_by", "updated_by")[:100]
    return render(request, "platformadmin/incidents.html", {
        "form": form, "incidents": incidents, "confirmed_count": PlatformIncident.objects.filter(classification="confirmed").count(),
        "unresolved_count": PlatformIncident.objects.exclude(status__in=["resolved", "closed"]).count(),
        "detection_state": "Unavailable", "detection_note": "No external incident detection provider is configured.",
    }, status=400 if request.method == "POST" else 200)


def _date_filter(request, field):
    """Return a bounded, validated inclusive date filter for a timestamp field."""
    today = timezone.localdate()
    try:
        start = date.fromisoformat(request.GET.get("from", ""))
    except (TypeError, ValueError):
        start = today - timedelta(days=6)
    try:
        end = date.fromisoformat(request.GET.get("to", ""))
    except (TypeError, ValueError):
        end = today
    if end < start:
        start, end = end, start
    if end > today:
        end = today
    if start > end:
        start = end
    if (end - start).days > 90:
        start = end - timedelta(days=90)
    start_at = timezone.make_aware(datetime.combine(start, time.min))
    end_at = timezone.make_aware(datetime.combine(end + timedelta(days=1), time.min))
    return {f"{field}__gte": start_at, f"{field}__lt": end_at}, start, end


def _daily_counts(querysets, field, start, end):
    counts = {}
    for queryset in querysets:
        for row in queryset.annotate(day=TruncDate(field)).values("day").order_by().annotate(total=Count("pk")):
            counts[row["day"]] = counts.get(row["day"], 0) + row["total"]
    days = (end - start).days + 1
    result = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        result.append({"label": day.strftime("%d %b"), "date": day.isoformat(), "count": counts.get(day, 0)})
    maximum = max((item["count"] for item in result), default=0)
    for item in result:
        item["height"] = round(item["count"] * 100 / maximum) if maximum else 0
    return result


@require_GET
@_platform_required
def audit(request):
    date_filter, start, end = _date_filter(request, "created_at")
    query = request.GET.get("q", "").strip()[:100]
    action = request.GET.get("action", "")[:30]
    outcome = request.GET.get("outcome", "")[:12]
    category = request.GET.get("category", "")[:20]
    actor = request.GET.get("actor", "").strip()[:80]
    account_relations = ("actor__team_member", "actor__platform_administrator",
        "subject__team_member", "subject__platform_administrator")
    event_qs = PlatformAuditEvent.objects.select_related("actor", "subject", *account_relations).filter(**date_filter)
    platform_qs = PlatformAdministratorAudit.objects.select_related("actor", "subject", *account_relations).filter(**date_filter)
    team_qs = TeamAudit.objects.select_related("actor", "subject", *account_relations).filter(**date_filter)
    if outcome in {"success", "rejected", "failure"}:
        event_qs = event_qs.filter(outcome=outcome)
        if outcome != "success":
            platform_qs = platform_qs.none()
            team_qs = team_qs.none()
    else:
        outcome = ""
    if category in {value for value, _label in PlatformAuditEvent.CATEGORIES}:
        event_qs = event_qs.filter(category=category)
        platform_qs = platform_qs.none()
        team_qs = team_qs.none()
    else:
        category = ""
    if action:
        event_qs = event_qs.filter(action=action)
        platform_qs = platform_qs.filter(action=action)
        team_qs = team_qs.filter(action=action)
    if actor:
        event_qs = event_qs.filter(Q(actor__username__icontains=actor) | Q(actor__first_name__icontains=actor) | Q(actor__last_name__icontains=actor))
        platform_qs = platform_qs.filter(Q(actor__username__icontains=actor) | Q(actor__first_name__icontains=actor) | Q(actor__last_name__icontains=actor))
        team_qs = team_qs.filter(Q(actor__username__icontains=actor) | Q(actor__first_name__icontains=actor) | Q(actor__last_name__icontains=actor))
    if query:
        event_qs = event_qs.filter(Q(action__icontains=query) | Q(category__icontains=query)
            | Q(resource_type__icontains=query) | Q(summary__icontains=query)
            | Q(actor__username__icontains=query) | Q(subject__username__icontains=query))
        platform_qs = platform_qs.filter(Q(action__icontains=query) | Q(actor__username__icontains=query) | Q(subject__username__icontains=query))
        team_qs = team_qs.filter(Q(action__icontains=query) | Q(actor__username__icontains=query) | Q(subject__username__icontains=query))
    event_page = Paginator(event_qs.order_by("-created_at", "-pk"), 25).get_page(request.GET.get("event_page"))
    platform_page = Paginator(platform_qs.order_by("-created_at", "-pk"), 20).get_page(request.GET.get("platform_page"))
    team_page = Paginator(team_qs.order_by("-created_at", "-pk"), 20).get_page(request.GET.get("team_page"))
    for event in event_page:
        event.actor_label = safe_account_label(event.actor)
        event.subject_label = safe_account_label(event.subject) if event.subject_id else "Not applicable"
    for event in platform_page:
        event.actor_label = safe_account_label(event.actor)
        event.subject_label = safe_account_label(event.subject) if event.subject_id else "Not applicable"
    for event in team_page:
        event.actor_label = safe_account_label(event.actor)
        event.subject_label = safe_account_label(event.subject) if event.subject_id else "Organisation configuration"
    chart = _daily_counts([event_qs, platform_qs, team_qs], "created_at", start, end)
    actions = sorted(set(PlatformAdministratorAudit.objects.values_list("action", flat=True)) |
        set(TeamAudit.objects.values_list("action", flat=True)) |
        set(PlatformAuditEvent.objects.values_list("action", flat=True)))
    if request.GET.get("export") == "csv":
        record_platform_audit(actor=request.user, category="audit", action="audit_exported",
            outcome="success", resource_type="platform_audit", summary="Filtered platform audit CSV exported.")
        return _audit_csv(event_qs, platform_qs, team_qs)
    return render(request, "platformadmin/audit.html", {
        "events": platform_page, "account_events": team_page,
        "platform_page": platform_page, "team_page": team_page, "event_page": event_page,
        "date_from": start.isoformat(), "date_to": end.isoformat(),
        "query": query, "action_filter": action, "outcome_filter": outcome,
        "category_filter": category, "actor_filter": actor,
        "chart": chart, "event_count": event_qs.count() + platform_qs.count() + team_qs.count(), "actions": actions,
    })


def _audit_csv(event_qs, platform_qs, team_qs):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="platform-audit.csv"'
    writer = csv.writer(response)
    writer.writerow(["timestamp", "category", "action", "outcome", "actor", "affected account", "resource", "summary"])
    def safe(value):
        value = str(value or "")
        return "'" + value if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value
    for event in event_qs.order_by("created_at", "pk").iterator(chunk_size=500):
        writer.writerow([safe(event.created_at.isoformat()), safe(event.category), safe(event.action), safe(event.outcome),
            safe(safe_account_label(event.actor) if event.actor_id else "Unavailable"),
            safe(safe_account_label(event.subject) if event.subject_id else ""), safe(event.resource_type), safe(event.summary)])
    for event in platform_qs.order_by("created_at", "pk").iterator(chunk_size=500):
        writer.writerow([safe(event.created_at.isoformat()), "account", safe(event.action), "success",
            safe(safe_account_label(event.actor) if event.actor_id else "Unavailable"),
            safe(safe_account_label(event.subject) if event.subject_id else ""), "platform_membership",
            "Historical platform membership audit event."])
    for event in team_qs.order_by("created_at", "pk").iterator(chunk_size=500):
        writer.writerow([safe(event.created_at.isoformat()), "account_or_organisation", safe(event.action), "success",
            safe(safe_account_label(event.actor) if event.actor_id else "Unavailable"),
            safe(safe_account_label(event.subject) if event.subject_id else ""), "legacy_audit_source",
            "Historical account or organisation audit event."])
    return response


@require_GET
@_platform_required
def audit_event(request, event_id):
    event = get_object_or_404(PlatformAuditEvent.objects.select_related("actor", "subject",
        "actor__team_member", "actor__platform_administrator", "subject__team_member",
        "subject__platform_administrator"), pk=event_id)
    event.actor_label = safe_account_label(event.actor)
    event.subject_label = safe_account_label(event.subject) if event.subject_id else "Not applicable"
    return render(request, "platformadmin/audit_event.html", {"event": event})


@require_http_methods(["GET", "POST"])
@_platform_required
def security(request):
    from .forms import SecurityReviewForm
    date_filter, start, end = _date_filter(request, "created_at")
    review_form = SecurityReviewForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and request.POST.get("action") == "review_security" and review_form.is_valid():
        review = review_form.save(commit=False)
        review.actor = request.user
        review.save()
        record_platform_audit(actor=request.user, category="security", action="security_review_recorded",
            outcome="success", resource_type="security_event_category",
            summary="Security review decision recorded without copying event identifiers.")
        return redirect("platformadmin:security")
    kind = request.GET.get("type", "all")
    logins = TeamLoginAttempt.objects.filter(**date_filter)
    challenges = OTP.objects.filter(**date_filter)
    throttles = PlatformSecurityEvent.objects.filter(**date_filter,
        category__in=["login_throttled", "otp_throttled"])
    if kind == "staff_login":
        challenges = challenges.none()
    elif kind == "otp":
        logins = logins.none()
        throttles = throttles.none()
    elif kind == "throttle":
        logins = logins.none()
        challenges = challenges.none()
    elif kind == "detection":
        logins = logins.none()
        challenges = challenges.none()
        throttles = throttles.none()
    else:
        kind = "all"
    outcome = request.GET.get("outcome", "all")
    if kind not in {"otp", "all"}:
        outcome = "all"
    if outcome in {"verified", "pending", "invalidated", "unknown"}:
        logins = logins.none()
        throttles = throttles.none()
        challenges = challenges.filter(verification_status=outcome)
    else:
        outcome = "all"
    login_chart = _daily_counts([logins], "created_at", start, end)
    otp_chart = _daily_counts([challenges], "created_at", start, end)
    throttle_chart = _daily_counts([throttles], "created_at", start, end)
    chart = []
    for login_day, otp_day, throttle_day in zip(login_chart, otp_chart, throttle_chart):
        chart.append({**login_day, "login_count": login_day["count"], "otp_count": otp_day["count"],
            "throttle_count": throttle_day["count"],
            "count": login_day["count"] + otp_day["count"] + throttle_day["count"]})
    maximum = max((item["count"] for item in chart), default=0)
    for item in chart:
        item["height"] = round(item["count"] * 100 / maximum) if maximum else 0
        item["login_height"] = round(item["login_count"] * 100 / maximum) if maximum else 0
        item["otp_height"] = round(item["otp_count"] * 100 / maximum) if maximum else 0
        item["throttle_height"] = round(item["throttle_count"] * 100 / maximum) if maximum else 0
    chart_width = max(740, min(2400, len(chart) * 68 + 64))
    plot_left, plot_top, plot_height = 54, 24, 166
    plot_width = chart_width - plot_left - 20
    bottom = plot_top + plot_height
    chart_max = max(1, max((item["count"] for item in chart), default=0))
    tick_step = max(1, (chart_max + 3) // 4)
    tick_values = sorted(set(range(0, chart_max + 1, tick_step)) | {chart_max})
    chart_ticks = [{"value": value, "x": plot_left - 10,
        "y": round(bottom - value * plot_height / chart_max),
        "label_y": round(bottom - value * plot_height / chart_max + 4)}
        for value in tick_values]
    label_step = max(1, (len(chart) + 13) // 14)
    group_width = plot_width / max(1, len(chart))
    bar_width = min(18, max(4, group_width * .18))
    for index, item in enumerate(chart):
        center = plot_left + group_width * (index + .5)
        group_start = center - (bar_width * 1.5 + 3)
        login_height = item["login_count"] * plot_height / chart_max
        otp_height = item["otp_count"] * plot_height / chart_max
        item.update({
            "login_x": round(group_start, 1),
            "login_bar_width": round(bar_width, 1),
            "login_y": round(bottom - login_height, 1),
            "login_svg_height": round(login_height, 1),
            "otp_x": round(group_start + bar_width + 3, 1),
            "otp_bar_width": round(bar_width, 1),
            "otp_y": round(bottom - otp_height, 1),
            "otp_svg_height": round(otp_height, 1),
            "throttle_x": round(group_start + (bar_width + 3) * 2, 1),
            "throttle_bar_width": round(bar_width, 1),
            "throttle_y": round(bottom - item["throttle_count"] * plot_height / chart_max, 1),
            "throttle_svg_height": round(item["throttle_count"] * plot_height / chart_max, 1),
            "axis_x": round(center, 1),
            "show_axis_label": index % label_step == 0 or index == len(chart) - 1,
        })
    filtered_logins = logins.count()
    filtered_challenges = challenges.count()
    filtered_throttles = throttles.count()
    other_security = PlatformSecurityEvent.objects.filter(**date_filter).exclude(
        category__in=["login_throttled", "otp_throttled"])
    if kind not in {"all", "detection"} or outcome != "all":
        other_security = other_security.none()
    other_security_count = other_security.count()
    event_rows = []
    event_rows.extend({"kind": "Failed staff sign-in", "outcome": "Rejected", "created_at": value["created_at"],
        "route": "accounts:team_login"} for value in logins.values("created_at").order_by("-created_at")[:200])
    event_rows.extend({"kind": "Resident OTP challenge", "outcome": value["verification_status"].replace("_", " ").title(),
        "created_at": value["created_at"], "route": "accounts:login"}
        for value in challenges.values("created_at", "verification_status").order_by("-created_at")[:200])
    event_rows.extend({"kind": "Authentication throttle", "outcome": "Rejected", "created_at": value["created_at"],
        "route": value["route_id"] or "Authentication"}
        for value in throttles.values("created_at", "route_id").order_by("-created_at")[:200])
    event_rows.extend({"kind": value.get_category_display(), "outcome": value.get_outcome_display(),
        "created_at": value.created_at, "route": value.route_id or "Authentication"}
        for value in other_security.order_by("-created_at")[:100])
    event_rows.sort(key=lambda item: item["created_at"], reverse=True)
    event_page = Paginator(event_rows, 25).get_page(request.GET.get("page"))
    recent_reviews = list(PlatformSecurityReview.objects.select_related("actor",
        "actor__team_member", "actor__platform_administrator")[:20])
    for review in recent_reviews:
        review.actor_label = safe_account_label(review.actor)
    return render(request, "platformadmin/security.html", {
        "failed_team_logins": filtered_logins, "otp_challenges": filtered_challenges,
        "throttle_events": filtered_throttles,
        "window_start": timezone.make_aware(datetime.combine(start, time.min)),
        "window_end": timezone.make_aware(datetime.combine(end, time.max)),
        "date_from": start.isoformat(), "date_to": end.isoformat(),
        "type_filter": kind, "outcome_filter": outcome, "chart": chart,
        "event_total": filtered_logins + filtered_challenges + filtered_throttles + other_security_count,
        "other_security_count": other_security_count,
        "event_page": event_page,
        "chart_width": chart_width, "chart_height": 250,
        "chart_wide": len(chart) > 14,
        "chart_ticks": chart_ticks, "chart_left": plot_left,
        "chart_right": plot_left + plot_width, "chart_top": plot_top,
        "chart_bottom": bottom, "chart_label_y": bottom + 22, "chart_max": chart_max,
        "has_events": filtered_logins + filtered_challenges + filtered_throttles + other_security_count > 0,
        "review_form": review_form,
        "recent_reviews": recent_reviews,
        "confirmed_incident_count": PlatformIncident.objects.filter(classification="confirmed").count(),
        "incident_detection_state": "Unavailable",
    }, status=400 if request.method == "POST" else 200)


@require_GET
@_platform_required
def recovery(request):
    return render(request, "platformadmin/recovery.html")


@require_GET
@_platform_required
def compliance(request):
    return render(request, "platformadmin/compliance.html")


@require_GET
@_platform_required
def about(request):
    environment = getattr(settings, "ENVIRONMENT", "Unknown")
    if environment not in {"development", "staging", "production", "test"}:
        environment = "Custom/unknown"
    return render(request, "platformadmin/about.html", {
        "release": getattr(settings, "DJANGO_RELEASE", "Not configured"),
        "built_at": getattr(settings, "DJANGO_BUILD_TIME", "Not configured"),
        "environment": environment,
        "database_engine": connection.vendor,
        "debug_mode": settings.DEBUG,
    })
