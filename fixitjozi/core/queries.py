from django.db.models import Count, Q, Exists, OuterRef, F, Max
from .models import Report
from .models import ResolutionFeedback
from .config import MIDRAND_BOUNDS
from .verification import observation_cutoff


def report_queryset():
    observations = Q(community_verifications__is_active=True,
        community_verifications__resolution_version=F("resolution_version"),
        community_verifications__observed_at__gte=observation_cutoff(),
        community_verifications__user__auth_user__is_active=True)
    return Report.objects.select_related("user", "user__auth_user", "assigned_to", "asset").prefetch_related("additional_photos").annotate(
        community_count=Count("community_verifications", filter=observations, distinct=True),
        community_last_seen=Max("community_verifications__observed_at", filter=observations),
        vote_count=Count("votes", distinct=True), resident_confirmed=Exists(ResolutionFeedback.objects.filter(
            report_id=OuterRef("pk"), user_id=OuterRef("user_id"), resolution_version=OuterRef("resolution_version"),
            is_resolved=True))).order_by("-created_at", "-pk")


def in_midrand(issues):
    west, south, east, north = MIDRAND_BOUNDS
    return issues.filter(Q(neighbourhood__in=dict(Report.NEIGHBOURHOODS)) | Q(address__icontains="Midrand") |
        Q(latitude__isnull=True) | Q(longitude__isnull=True) |
        Q(latitude__gte=south, latitude__lte=north, longitude__gte=west, longitude__lte=east))


def statistics():
    counts = Report.objects.aggregate(total=Count("id"), resolved=Count("id", filter=Q(status="resolved")))
    counts["open"] = counts["total"] - counts["resolved"]
    return counts


def filtered_reports(params):
    issues = report_queryset()
    if params.get("unlocated") == "1":
        issues = issues.filter(Q(latitude__isnull=True) | Q(longitude__isnull=True))
    term = params.get("q", "").strip()[:200]
    if term:
        issues = issues.filter(Q(title__icontains=term) | Q(description__icontains=term) |
            Q(address__icontains=term) | Q(neighbourhood__icontains=term) | Q(reference_number__icontains=term))
    for parameter, field, choices in [("category", "issue_type", Report.ISSUE_TYPES),
            ("status", "status", Report.STATUS_CHOICES), ("neighbourhood", "neighbourhood", Report.NEIGHBOURHOODS)]:
        if params.get(parameter) in dict(choices):
            issues = issues.filter(**{field: params[parameter]})
    if params.get("sort") == "votes":
        return issues.order_by("-vote_count", "-created_at", "-pk")
    if params.get("sort") == "oldest":
        return issues.order_by("created_at", "pk")
    return issues
