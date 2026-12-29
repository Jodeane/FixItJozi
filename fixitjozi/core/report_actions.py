"""One set of report mutation handlers shared by admin and worker URLs."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST
from .forms import StatusUpdateForm, WorkerUpdateForm, RepairEvidenceForm
from .models import Report
from .navigation import safe_next
from .presentation import detail_context, job_map_data
from .roles import can_work_on, role_for
from .services import apply_staff_update


@login_required(login_url="accounts:team_login")
@require_POST
def staff_update(request, reference, portal_role=None):
    if portal_role and role_for(request.user) != portal_role:
        return HttpResponseForbidden("Use the workspace for your account role.")
    issue = get_object_or_404(Report, reference_number__iexact=reference)
    if not can_work_on(request.user, issue) or (role_for(request.user) == "worker" and issue.status == "resolved"):
        return HttpResponseForbidden(_("Staff access is required to update report status."))
    if role_for(request.user) == "worker" and set(request.POST) - {"status", "note", "next", "csrfmiddlewaretoken"}:
        return HttpResponseForbidden("Only an administrator can change priority or assignments.")
    form = StatusUpdateForm(request.POST) if role_for(request.user) == "admin" else WorkerUpdateForm(request.POST)
    if form.is_valid():
        apply_staff_update(issue, form.cleaned_data, request.user)
        messages.success(request, _("Status, responsibility and public update saved."))
        if request.POST.get("next"):
            return redirect(safe_next(request, "dashboard"))
        return redirect("workers:job" if portal_role == "worker" else "report_detail", reference=issue.reference_number)
    context = detail_context(request, issue)
    context["status_form"] = form
    if portal_role == "worker":
        context.update(worker_job=True, job_map_data=job_map_data([issue]))
    return render(request, "workers/job_detail.html" if portal_role == "worker" else "core/report_detail.html", context, status=400)


@login_required(login_url="accounts:team_login")
@require_POST
def repair_evidence(request, reference, portal_role=None):
    if portal_role and role_for(request.user) != portal_role:
        return HttpResponseForbidden("Use the workspace for your account role.")
    issue = get_object_or_404(Report, reference_number__iexact=reference)
    if not can_work_on(request.user, issue) or (role_for(request.user) == "worker" and issue.status == "resolved"):
        return HttpResponseForbidden(_("Only project staff can record repair evidence."))
    if role_for(request.user) == "worker" and "priority" in request.POST:
        return HttpResponseForbidden("Only an administrator can assess priority.")
    form = RepairEvidenceForm(request.POST, request.FILES, auto_id="repair_%s")
    if form.is_valid():
        apply_staff_update(issue, {"status": "resolved", "note": form.cleaned_data["note"]}, request.user, form.cleaned_data["photo"])
        messages.success(request, _("Repair evidence saved. The reporting resident can now review and confirm it."))
        return redirect("workers:job" if portal_role == "worker" else "report_detail", reference=issue.reference_number)
    context = detail_context(request, issue)
    context["repair_form"] = form
    if portal_role == "worker":
        context.update(worker_job=True, job_map_data=job_map_data([issue]))
    return render(request, "workers/job_detail.html" if portal_role == "worker" else "core/report_detail.html", context, status=400)
