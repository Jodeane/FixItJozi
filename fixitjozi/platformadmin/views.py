from datetime import date, datetime, time, timedelta
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.storage import default_storage
from django.core.paginator import Paginator
from django.db import connection
from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET

from core.models import PlatformAdministrator, PlatformAdministratorAudit, TeamAudit, TeamLoginAttempt, OTP
from core.roles import is_platform_administrator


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
    for event in PlatformAdministratorAudit.objects.select_related("actor", "subject")[:12]:
        activity.append({"summary": f"System Administrator access {event.get_action_display().lower()}",
            "subject": event.subject.get_username() if event.subject_id else "Account unavailable",
            "actor": event.actor.get_username() if event.actor_id else "Actor unavailable",
            "when": event.created_at, "url": "platformadmin:audit"})
    for event in TeamAudit.objects.select_related("actor", "subject")[:12]:
        activity.append({"summary": event.summary, "subject": event.subject.get_username() if event.subject_id else "Organisation",
            "actor": event.actor.get_username() if event.actor_id else "Actor unavailable",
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
    checks.extend([
        ("Background jobs", "Unknown", "No background-job monitor is configured."),
        ("Backups", "Unknown", "No backup provider or verified backup evidence is configured."),
        ("Uptime", "Unavailable", "No external uptime measurement is connected."),
    ])
    return checks


@require_GET
@_platform_required
def health(request):
    checks = _health_checks()
    coverage = [
        ("Request performance", "Unavailable", "No request instrumentation or retention store is configured."),
        ("Application errors", "Unavailable", "No sanitised error aggregation source is configured."),
        ("Security activity", "Available", "Aggregated staff login-attempt and resident OTP challenge records."),
        ("Administrative audit", "Available", "Platform access and account/organisation audit records."),
        ("Recovery evidence", "Unknown", "No backup inventory or verified restore-test evidence is connected."),
    ]
    coverage_total = len(coverage)
    coverage_summary = []
    for status, label in (("Available", "Connected"), ("Unavailable", "Unavailable"), ("Unknown", "Unknown")):
        count = sum(1 for _name, value, _detail in coverage if value == status)
        coverage_summary.append({"label": label, "count": count,
            "width": round(count * 100 / coverage_total) if coverage_total else 0,
            "state": status.lower()})
    return render(request, "platformadmin/health.html", {"checks": checks, "coverage": coverage,
        "checked_at": timezone.now(), "coverage_summary": coverage_summary,
        "coverage_total": coverage_total})


@require_GET
@_platform_required
def performance(request):
    return render(request, "platformadmin/performance.html", {"range_days": 24})


@require_GET
@_platform_required
def application_errors(request):
    return render(request, "platformadmin/application_errors.html")


@require_GET
@_platform_required
def incidents(request):
    return render(request, "platformadmin/incidents.html")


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
    actor = request.GET.get("actor", "").strip()[:80]
    platform_qs = PlatformAdministratorAudit.objects.select_related("actor", "subject").filter(**date_filter)
    team_qs = TeamAudit.objects.select_related("actor", "subject").filter(**date_filter)
    if action:
        platform_qs = platform_qs.filter(action=action)
        team_qs = team_qs.filter(action=action)
    if actor:
        platform_qs = platform_qs.filter(Q(actor__username__icontains=actor) | Q(actor__first_name__icontains=actor) | Q(actor__last_name__icontains=actor))
        team_qs = team_qs.filter(Q(actor__username__icontains=actor) | Q(actor__first_name__icontains=actor) | Q(actor__last_name__icontains=actor))
    if query:
        platform_qs = platform_qs.filter(Q(action__icontains=query) | Q(actor__username__icontains=query) | Q(subject__username__icontains=query))
        team_qs = team_qs.filter(Q(action__icontains=query) | Q(actor__username__icontains=query) | Q(subject__username__icontains=query))
    platform_page = Paginator(platform_qs.order_by("-created_at", "-pk"), 20).get_page(request.GET.get("platform_page"))
    team_page = Paginator(team_qs.order_by("-created_at", "-pk"), 20).get_page(request.GET.get("team_page"))
    chart = _daily_counts([platform_qs, team_qs], "created_at", start, end)
    actions = sorted(set(PlatformAdministratorAudit.objects.values_list("action", flat=True)) |
        set(TeamAudit.objects.values_list("action", flat=True)))
    return render(request, "platformadmin/audit.html", {
        "events": platform_page, "account_events": team_page,
        "platform_page": platform_page, "team_page": team_page,
        "date_from": start.isoformat(), "date_to": end.isoformat(),
        "query": query, "action_filter": action, "actor_filter": actor,
        "chart": chart, "event_count": platform_qs.count() + team_qs.count(), "actions": actions,
    })


@require_GET
@_platform_required
def security(request):
    date_filter, start, end = _date_filter(request, "created_at")
    kind = request.GET.get("type", "all")
    logins = TeamLoginAttempt.objects.filter(**date_filter)
    challenges = OTP.objects.filter(**date_filter)
    if kind == "staff_login":
        challenges = challenges.none()
    elif kind == "otp":
        logins = logins.none()
    else:
        kind = "all"
    outcome = request.GET.get("outcome", "all")
    if kind == "staff_login":
        outcome = "all"
    if outcome == "verified":
        logins = logins.none()
        challenges = challenges.filter(is_verified=True)
    elif outcome == "not_verified":
        logins = logins.none()
        challenges = challenges.filter(is_verified=False)
    else:
        outcome = "all"
    login_chart = _daily_counts([logins], "created_at", start, end)
    otp_chart = _daily_counts([challenges], "created_at", start, end)
    chart = []
    for login_day, otp_day in zip(login_chart, otp_chart):
        chart.append({**login_day, "login_count": login_day["count"], "otp_count": otp_day["count"],
            "count": login_day["count"] + otp_day["count"]})
    maximum = max((item["count"] for item in chart), default=0)
    for item in chart:
        item["height"] = round(item["count"] * 100 / maximum) if maximum else 0
        item["login_height"] = round(item["login_count"] * 100 / maximum) if maximum else 0
        item["otp_height"] = round(item["otp_count"] * 100 / maximum) if maximum else 0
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
    bar_width = min(28, max(6, group_width * .24))
    for index, item in enumerate(chart):
        center = plot_left + group_width * (index + .5)
        login_height = item["login_count"] * plot_height / chart_max
        otp_height = item["otp_count"] * plot_height / chart_max
        item.update({
            "login_x": round(center - bar_width - 2, 1),
            "login_bar_width": round(bar_width, 1),
            "login_y": round(bottom - login_height, 1),
            "login_svg_height": round(login_height, 1),
            "otp_x": round(center + 2, 1),
            "otp_bar_width": round(bar_width, 1),
            "otp_y": round(bottom - otp_height, 1),
            "otp_svg_height": round(otp_height, 1),
            "axis_x": round(center, 1),
            "show_axis_label": index % label_step == 0 or index == len(chart) - 1,
        })
    filtered_logins = logins.count()
    filtered_challenges = challenges.count()
    return render(request, "platformadmin/security.html", {
        "failed_team_logins": filtered_logins, "otp_challenges": filtered_challenges,
        "window_start": timezone.make_aware(datetime.combine(start, time.min)),
        "window_end": timezone.make_aware(datetime.combine(end, time.max)),
        "date_from": start.isoformat(), "date_to": end.isoformat(),
        "type_filter": kind, "outcome_filter": outcome, "chart": chart,
        "event_total": filtered_logins + filtered_challenges,
        "chart_width": chart_width, "chart_height": 250,
        "chart_wide": len(chart) > 14,
        "chart_ticks": chart_ticks, "chart_left": plot_left,
        "chart_right": plot_left + plot_width, "chart_top": plot_top,
        "chart_bottom": bottom, "chart_label_y": bottom + 22, "chart_max": chart_max,
        "has_events": filtered_logins + filtered_challenges > 0,
    })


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
