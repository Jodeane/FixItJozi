"""Small service functions used by both the HTML views and JSON API."""
import base64
import json
import logging
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured, PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from .config import TEAM_BY_CATEGORY
from .models import Report, ReportUpdate, Team, TeamMember, UserProfile
from .roles import can_work_on, role_for

logger = logging.getLogger("fixitjozi.otp")


class DeliveryError(Exception):
    pass


def profile_for(user):
    profile, _ = UserProfile.objects.get_or_create(auth_user=user, defaults={"phone": f"staff-{user.pk}"})
    return profile


def deliver_otp(phone, code):
    if settings.OTP_DELIVERY_BACKEND == "console":
        if not settings.DEBUG:
            raise ImproperlyConfigured("Terminal OTP delivery requires DEBUG=True. Configure SMS before production use.")
        logger.info("[FixIt Jozi development OTP] %s: %s (valid for %s minutes)", phone, code, settings.OTP_TTL_SECONDS // 60)
        return
    if settings.OTP_DELIVERY_BACKEND != "twilio":
        raise ImproperlyConfigured("Choose console or twilio for OTP_DELIVERY_BACKEND.")
    sid, token, sender = settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN, settings.TWILIO_FROM_NUMBER
    if not all([sid, token, sender]):
        raise ImproperlyConfigured("Twilio account, token and sender settings are required.")
    credentials = base64.b64encode(f"{sid}:{token}".encode()).decode()
    payload = urlencode({"To": phone, "From": sender,
        "Body": f"Your FixIt Jozi code is {code}. It expires in {settings.OTP_TTL_SECONDS // 60} minutes. Do not share it."}).encode()
    request = Request(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json", data=payload,
        headers={"Authorization": "Basic " + credentials, "Content-Type": "application/x-www-form-urlencoded"}, method="POST")
    try:
        with urlopen(request, timeout=8) as response:
            result = json.load(response)
        if not result.get("sid") or result.get("status") in {"failed", "undelivered"}:
            raise DeliveryError("SMS delivery was rejected.")
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        # Provider responses can contain credentials or phone details; don't log the body.
        logger.warning("OTP delivery failed (%s).", type(exc).__name__)
        raise DeliveryError("SMS delivery is temporarily unavailable.") from exc


@transaction.atomic
def create_report(form, profile, submission_key=None):
    if submission_key:
        existing = Report.objects.filter(submission_key=submission_key).first()
        if existing:
            if existing.user_id != profile.pk:
                raise ValueError("This submission key is already in use.")
            return existing, False
    issue = form.save(commit=False)
    issue.user = profile
    issue.submission_key = submission_key
    issue.priority = "unreviewed"
    issue.priority_assessed_by = None
    issue.priority_assessed_at = None
    if form.asset:
        from .assets import bind_asset
        bind_asset(issue, form.asset)
    issue.save()
    form.save_evidence(issue)
    ReportUpdate.objects.create(report=issue, status="logged", actor=profile.auth_user,
        note="Report received in FixIt Jozi. Awaiting review by the project team.")
    return issue, True


@transaction.atomic
def apply_staff_update(issue, data, staff, repair_photo=None):
    issue = Report.objects.select_for_update().get(pk=issue.pk)
    if not can_work_on(staff, issue):
        raise PermissionDenied("Only administrators or the assigned worker can update this report.")
    if role_for(staff) == "worker":
        if "priority" in data or data.get("assigned_to") or data.get("assigned_team"):
            raise PermissionDenied("Only administrators can change priority or assignments.")
        if issue.status == "resolved":
            raise PermissionDenied("This job is complete. An administrator or resident must reopen it first.")
        if data["status"] not in {"in_progress", "resolved"}:
            raise PermissionDenied("Workers can start work or submit repair evidence.")
        if data["status"] == "resolved" and repair_photo is None:
            raise ValidationError("Add a repair photo before completing a job.")
    if role_for(staff) == "admin":
        selected_team = data.get("assigned_team") or issue.assigned_team
        if selected_team and not Team.objects.filter(code=selected_team, is_active=True).exists():
            raise ValidationError("Choose an active, configured team for this report.")
        assigned_worker_id = getattr(data.get("assigned_to"), "pk", None)
        if assigned_worker_id:
            member = TeamMember.objects.filter(user_id=assigned_worker_id, role="worker", user__is_active=True,
                user__is_staff=False, user__is_superuser=False).select_related("team_record").first()
            if member is None:
                raise ValidationError("Reports can only be allocated to an active Worker account.")
            if member.team_record_id and not member.team_record.is_active:
                raise ValidationError("The selected worker belongs to an inactive team.")
            if member.team_record_id and selected_team and member.team_record.code != selected_team:
                raise ValidationError("The selected worker is not a member of the selected team.")
            expertise = set(member.expertise_links.values_list("category", flat=True))
            if expertise and issue.issue_type not in expertise:
                raise ValidationError("The selected worker is not configured for this report category.")
    assessed_priority = data.get("priority")
    if assessed_priority and assessed_priority not in dict(Report.ASSESSED_PRIORITIES):
        raise ValidationError("Choose Low, Medium or High priority.")
    priority_changed = bool(assessed_priority and (assessed_priority != issue.priority or issue.priority_assessed_at is None))
    old_status = issue.status
    if priority_changed:
        issue.priority = assessed_priority
        issue.priority_assessed_by = staff
        issue.priority_assessed_at = timezone.now()
    new_resolution = data["status"] == "resolved" and (issue.status != "resolved" or repair_photo is not None)
    if new_resolution:
        issue.resolution_version += 1
        issue.resolved_at = timezone.now()
    issue.status = data["status"]
    issue.assigned_team = data.get("assigned_team") or issue.assigned_team
    issue.assigned_to = data.get("assigned_to") or issue.assigned_to
    if issue.status != "logged":
        default_team = TEAM_BY_CATEGORY.get(issue.issue_type, "general")
        if not issue.assigned_team and Team.objects.filter(code=default_team, is_active=True).exists():
            issue.assigned_team = default_team
    issue.save(update_fields=["status", "assigned_team", "assigned_to", "priority", "priority_assessed_by", "priority_assessed_at", "resolution_version", "resolved_at", "updated_at"])
    note = f"Priority assessed: {issue.get_priority_display()}. {data['note']}" if priority_changed else data["note"]
    kind = "repair" if repair_photo is not None else "priority" if priority_changed and issue.status == old_status else "status"
    ReportUpdate.objects.create(report=issue, status=issue.status, actor=staff, note=note,
        photo=repair_photo, kind=kind, priority=issue.priority if priority_changed else "", resolution_version=issue.resolution_version)
    return issue
