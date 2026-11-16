"""Recorded operational metrics, with explicit time scopes and no inferred fixes."""
from datetime import datetime, timedelta
from statistics import mean, median

from django.db.models import Count, F, Min, Max, Q
from django.db.models.functions import TruncMonth
from django.utils import timezone

from core.models import Report


def assignment_scope():
    return Q(assigned_to__is_active=True, assigned_to__team_member__role="worker") | Q(assigned_team__gt="")


def report_scope(filters, now=None):
    now = now or timezone.now()
    scoped = Report.objects.filter(created_at__lte=now)
    for key, field in [("category", "issue_type"), ("neighbourhood", "neighbourhood"),
        ("status", "status"), ("priority", "priority"), ("department", "assigned_team")]:
        if filters.get(key):
            scoped = scoped.filter(**{field: filters[key]})
    if filters.get("service_department"):
        scoped = scoped.filter(department=filters["service_department"])
    eligible = assignment_scope()
    if filters.get("allocation") == "allocated":
        scoped = scoped.filter(eligible).distinct()
    elif filters.get("allocation") == "unallocated":
        scoped = scoped.exclude(eligible).distinct()
    return scoped


def analytics_data(filters, now=None):
    now = now or timezone.now()
    period = filters.get("period") or "90"
    start = None if period == "all" else now - timedelta(days=int(period))
    scoped = report_scope(filters, now)
    if filters.get("start_date"):
        start = timezone.make_aware(datetime.combine(filters["start_date"], datetime.min.time()))
    end = (timezone.make_aware(datetime.combine(filters["end_date"], datetime.min.time()))
        + timedelta(days=1)) if filters.get("end_date") else None
    incoming = scoped
    if start:
        incoming = incoming.filter(created_at__gte=start)
    if end:
        incoming = incoming.filter(created_at__lt=end)
    eligible_assignment = assignment_scope()
    if filters.get("allocation"):
        incoming = incoming.filter(eligible_assignment) if filters["allocation"] == "allocated" else incoming.exclude(eligible_assignment)
        incoming = incoming.distinct()
    backlog = scoped.exclude(status="resolved")
    completed = scoped.filter(status="resolved", resolved_at__lte=now)
    if start:
        completed = completed.filter(resolved_at__gte=start)
    if end:
        completed = completed.filter(resolved_at__lt=end)
    valid_completed = completed.filter(resolved_at__gte=F("created_at"))
    durations = [(end - begin).total_seconds() / 3600 for begin, end in
        valid_completed.values_list("created_at", "resolved_at")]
    ageing = []
    for label, lower, upper in [("Under 7 days",0,7),("7–13 days",7,14),("14–29 days",14,30),("30+ days",30,None)]:
        bucket = backlog.filter(created_at__lte=now - timedelta(days=lower))
        if upper:
            bucket = bucket.filter(created_at__gt=now - timedelta(days=upper))
        ageing.append({"label":label, "count":bucket.count()})
    maximum = max((row["count"] for row in ageing), default=0)
    for row in ageing:
        row["percent"] = round(row["count"] / maximum * 100) if maximum else 0
    ageing_limit = now - timedelta(days=30)

    def workload_rows(fields):
        return list(backlog.order_by().values(*fields).annotate(total=Count("pk"),
            in_progress=Count("pk",filter=Q(status="in_progress")),
            ageing=Count("pk",filter=Q(created_at__lte=ageing_limit)), oldest=Min("created_at")).order_by("-total", *fields))

    teams = workload_rows(["assigned_team"])
    for row in teams:
        row["label"] = dict(Report.TEAMS).get(row["assigned_team"], "Team not assigned")
        row["oldest_days"] = (now - row["oldest"]).days
    people = workload_rows(["assigned_to_id", "assigned_to__username", "assigned_to__first_name", "assigned_to__last_name", "assigned_to__is_active"])
    for row in people:
        row["label"] = (f'{row["assigned_to__first_name"] or ""} {row["assigned_to__last_name"] or ""}'.strip()
            or row["assigned_to__username"] or "No staff member assigned")
        row["oldest_days"] = (now - row["oldest"]).days

    def repeated(query, fields):
        return list(query.order_by().values(*fields).annotate(total=Count("pk"),
            open=Count("pk",filter=~Q(status="resolved")), first=Min("created_at"), last=Max("created_at"))
            .filter(total__gte=2).order_by("-total", "-last")[:10])

    by_asset = repeated(incoming.filter(asset__isnull=False), ["asset_id", "asset__code", "asset__name", "issue_type"])
    by_area = repeated(incoming.filter(asset__isnull=True).exclude(neighbourhood=""), ["neighbourhood", "issue_type"])
    for row in [*by_asset, *by_area]:
        row["category"] = str(dict(Report.ISSUE_TYPES).get(row["issue_type"], row["issue_type"]))
        row["place"] = (f'{row["asset__code"]} · {row["asset__name"]}' if "asset_id" in row
            else row["neighbourhood"] or "Neighbourhood not recorded")
    oldest = list(backlog.order_by("created_at", "pk")[:10])
    for issue in oldest:
        issue.waiting_days = (now - issue.created_at).days
    confirmed = scoped.filter(status="resolved", user__isnull=False,
        feedback__user_id=F("user_id"), feedback__resolution_version=F("resolution_version"),
        feedback__is_resolved=True).distinct()
    reopened = scoped.exclude(status="resolved").filter(updates__kind="reopened").distinct()
    allocated = backlog.filter(eligible_assignment).distinct()
    recent_observation = Q(community_verifications__is_active=True,
        community_verifications__resolution_version=F("resolution_version"),
        community_verifications__observed_at__gte=now-timedelta(days=30),
        community_verifications__user__auth_user__is_active=True)
    follow_up = backlog.filter(Q(priority="unreviewed") | ~eligible_assignment | recent_observation).distinct()
    category_rows = list(scoped.order_by().values("issue_type").annotate(total=Count("pk")).order_by("issue_type"))
    status_rows = list(scoped.order_by().values("status").annotate(total=Count("pk")).order_by("status"))
    area_rows = list(scoped.order_by().values("neighbourhood").annotate(total=Count("pk")).order_by("-total", "neighbourhood"))
    creation_trend = list(incoming.annotate(month=TruncMonth("created_at")).order_by().values("month").annotate(total=Count("pk")).order_by("month"))
    for rows, key, choices in [(category_rows, "issue_type", dict(Report.ISSUE_TYPES)), (status_rows, "status", dict(Report.STATUS_CHOICES))]:
        for row in rows:
            row["label"] = choices.get(row[key], row[key])
    for row in area_rows:
        row["label"] = row["neighbourhood"] or "Area not recorded"
    for rows in (category_rows, status_rows, area_rows, creation_trend):
        maximum = max((row["total"] for row in rows), default=0)
        for row in rows:
            row["percent"] = round(row["total"] * 100 / maximum) if maximum else 0
            if "month" in row:
                row["label"] = timezone.localtime(row["month"]).strftime("%b %Y")
    for rows in (teams,):
        maximum = max((row["total"] for row in rows), default=0)
        for row in rows:
            row["percent"] = round(row["total"] * 100 / maximum) if maximum else 0
    resolved_count = scoped.filter(status="resolved").count()
    resolution_split = [{"label": "Staff marked resolved", "total": resolved_count},
        {"label": "Unresolved backlog", "total": backlog.count()}]
    split_maximum = max((row["total"] for row in resolution_split), default=0)
    for row in resolution_split:
        row["percent"] = round(row["total"] * 100 / split_maximum) if split_maximum else 0
    high_by_team = list(backlog.filter(priority="high").order_by().values("assigned_team")
        .annotate(total=Count("pk")).order_by("-total", "assigned_team"))
    for row in high_by_team:
        row["label"] = dict(Report.TEAMS).get(row["assigned_team"], "Team not assigned")
    high_maximum = max((row["total"] for row in high_by_team), default=0)
    for row in high_by_team:
        row["percent"] = round(row["total"] * 100 / high_maximum) if high_maximum else 0
    resolution_by_month = {}
    for created_at, resolved_at in valid_completed.values_list("created_at", "resolved_at"):
        hours = (resolved_at - created_at).total_seconds() / 3600
        month = timezone.localtime(resolved_at).strftime("%Y-%m")
        bucket = resolution_by_month.setdefault(month, {"label": timezone.localtime(resolved_at).strftime("%b %Y"), "total": 0, "hours": []})
        bucket["total"] += 1
        bucket["hours"].append(hours)
    resolution_trend = [{"label": row["label"], "total": row["total"],
        "mean_hours": round(mean(row["hours"]), 1)} for _, row in sorted(resolution_by_month.items())]
    return {"as_of":now, "period":period, "total":scoped.count(), "incoming":incoming.count(), "open_total":backlog.count(),
        "resolved_current":scoped.filter(status="resolved").count(), "confirmed_total":confirmed.count(),
        "reopened_total":reopened.count(), "allocated_total":allocated.count(),
        "unassigned":backlog.exclude(eligible_assignment).distinct().count(), "awaiting_assessment":backlog.filter(priority="unreviewed").count(),
        "follow_up_total":follow_up.count(), "high_open":backlog.filter(priority="high").count(),
        "aged_total":backlog.filter(created_at__lte=ageing_limit).count(), "categories":category_rows,
        "statuses":status_rows, "areas":area_rows, "creation_trend":creation_trend,
        "resolution_trend":resolution_trend, "resolution_split":resolution_split,
        "high_by_team":high_by_team,
        "completed_total":completed.count(), "timed_count":len(durations),
        "mean_hours":round(mean(durations),1) if durations else None, "median_hours":round(median(durations),1) if durations else None,
        "missing_completion_dates":scoped.filter(status="resolved", resolved_at__isnull=True).count(),
        "invalid_completion_dates":scoped.filter(status="resolved").filter(Q(resolved_at__lt=F("created_at")) | Q(resolved_at__gt=now)).count(),
        "ageing":ageing, "teams":teams, "people":people[:20], "people_total":len(people),
        "recurring_assets":by_asset, "recurring_areas":by_area, "oldest_reports":oldest}
