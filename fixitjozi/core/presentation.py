"""Shared report detail context for the site and role portals."""
from .forms import RepairEvidenceForm, StatusUpdateForm, WorkerUpdateForm
from .models import Report
from .roles import can_work_on, role_for
from django.utils.translation import gettext as _
from django.urls import reverse
from .verification import verification_context


def detail_context(request, issue):
    current = [key for key, _ in Report.STATUS_CHOICES].index(issue.status)
    updates = list(issue.updates.all())
    recorded = {update.status for update in updates}
    owner = bool(request.user.is_authenticated and issue.user_id and issue.user.auth_user_id == request.user.pk)
    feedback = issue.feedback.filter(user_id=issue.user_id, resolution_version=issue.resolution_version).first() if issue.user_id else None
    confirmed = bool(issue.status == "resolved" and feedback and feedback.is_resolved)
    timeline = []
    for index, (key, label) in enumerate(Report.STATUS_CHOICES):
        matching = [update for update in updates if update.status == key and update.kind not in {"confirmation", "edit", "priority"}]
        if key == "resolved":
            matching = [update for update in matching if update.resolution_version == issue.resolution_version]
        timeline.append({"status": key, "label": _("Marked resolved") if key == "resolved" else label,
            "reached": index <= current and (key in recorded or key in {"logged", issue.status}),
            "current": index == current and not confirmed,
            "date": matching[-1].created_at if matching else issue.created_at if key == "logged" else None})
    timeline.append({"status": "confirmed", "label": _("Resident confirmed"), "reached": confirmed, "current": confirmed,
        "date": feedback.updated_at if confirmed else None})
    return {**verification_context(issue, request.user), "report": issue, "updates": updates, "timeline": timeline,
        "can_feedback": owner and issue.status == "resolved", "can_edit": owner and issue.status == "logged",
        "feedback": feedback if owner else None, "resident_confirmed": confirmed,
        "repair_updates": [update for update in updates if update.photo],
        "current_repair": next((update for update in reversed(updates) if update.photo and update.resolution_version == issue.resolution_version), None),
        "repair_form": RepairEvidenceForm(auto_id="repair_%s"), "resolution_feedback": feedback,
        "voted": issue.votes.filter(user__auth_user=request.user).exists() if request.user.is_authenticated else False,
        "vote_count": issue.votes.count(), "created": request.GET.get("created") == "1" and owner,
        "can_manage_report": can_work_on(request.user, issue) and (role_for(request.user) == "admin" or issue.status != "resolved"),
        "status_form": (StatusUpdateForm(initial={"status": issue.status, "priority": issue.priority if issue.priority != "unreviewed" else "", "assigned_to": issue.assigned_to_id, "assigned_team": issue.assigned_team})
            if role_for(request.user) == "admin" else WorkerUpdateForm(initial={"status": "in_progress"}))}


def job_map_data(issues):
    return [{"reference": issue.reference_number, "title": issue.title, "latitude": issue.latitude,
        "longitude": issue.longitude, "address": issue.address, "approximate": issue.location_accuracy == "area",
        "status": str(issue.get_status_display()), "priority": str(issue.get_priority_display()),
        "url": reverse("workers:job", args=[issue.reference_number])} for issue in issues
        if issue.latitude is not None and issue.longitude is not None
        and -90 <= issue.latitude <= 90 and -180 <= issue.longitude <= 180]
