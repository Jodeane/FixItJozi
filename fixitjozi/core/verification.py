"""Neighbour observations are independent of support and reporter feedback."""
from datetime import timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count, Max
from django.utils import timezone

from .models import CommunityVerification, Report
from .roles import role_for
from .services import profile_for

OBSERVATION_DAYS = 30


def observation_cutoff():
    return timezone.now() - timedelta(days=OBSERVATION_DAYS)


def can_verify(user, issue):
    return bool(user.is_authenticated and user.is_active and role_for(user) == "resident"
        and (not issue.user_id or issue.user.auth_user_id != user.pk))


def current_observations(issue):
    return issue.community_verifications.filter(resolution_version=issue.resolution_version, is_active=True,
        observed_at__gte=observation_cutoff(), user__auth_user__is_active=True)


def verification_context(issue, user):
    observations = current_observations(issue)
    if hasattr(issue, "community_count"):
        count, last_seen = issue.community_count, issue.community_last_seen
    else:
        summary = observations.aggregate(count=Count("pk"), last_seen=Max("observed_at"))
        count, last_seen = summary["count"], summary["last_seen"]
    mine = observations.filter(user__auth_user=user).first() if user.is_authenticated else None
    return {"community_count": count, "community_last_seen": last_seen,
        "community_window_days": OBSERVATION_DAYS, "community_verification": mine,
        "can_community_verify": can_verify(user, issue),
        "community_needs_review": issue.status == "resolved" and count > 0}


@transaction.atomic
def record_observation(issue, user, confirmed, resolution_version):
    issue = Report.objects.select_for_update().select_related("user").get(pk=issue.pk)
    if not can_verify(user, issue):
        raise PermissionDenied("Only signed-in residents other than the reporter can add a neighbour observation.")
    if not isinstance(confirmed, bool) or not isinstance(resolution_version, int) or isinstance(resolution_version, bool):
        raise ValidationError("Send confirmed as true or false and the repair version as an integer.")
    if resolution_version != issue.resolution_version:
        raise ValidationError("The repair information changed. Review the latest report before confirming.", code="stale_repair")
    profile = profile_for(user)
    lookup = {"report": issue, "user": profile, "resolution_version": resolution_version}
    if confirmed:
        CommunityVerification.objects.update_or_create(**lookup, defaults={"is_active": True, "observed_at": timezone.now()})
    else:
        CommunityVerification.objects.filter(**lookup).update(is_active=False)
    # No status, priority, reporter feedback or repair evidence is changed.
    return issue
