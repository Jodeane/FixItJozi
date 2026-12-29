from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from core.follow_up import follow_up_state
from core.models import (DepartmentAssignmentAudit, ExternalHandoff, GeographicArea,
    InternalFollowUpRule, Report, TeamAudit, TeamMember, ServiceDepartment, Team)
from core.navigation import safe_next
from core.routing import assign_report_department
from core.roles import is_system_administrator
from .forms import (ExternalHandoffForm, GeographicAreaForm, InternalFollowUpRuleForm,
    ServiceDepartmentForm)
from .services import require_admin, require_system_admin


def _audit(actor, action, summary):
    TeamAudit.objects.create(actor=actor, action=action, summary=summary)


@login_required(login_url="accounts:team_login")
@never_cache
@require_GET
def departments(request):
    require_admin(request.user)
    items = ServiceDepartment.objects.annotate(
        worker_count=Count("team_members", filter=Q(team_members__user__is_active=True, team_members__role="worker"), distinct=True),
        open_work=Count("reports", filter=~Q(reports__status="resolved"), distinct=True)).prefetch_related("category_links", "teams")
    return render(request, "administration/departments.html", {"departments": items,
        "teams": Team.objects.filter(is_active=True).select_related("department").order_by("name")})


@login_required(login_url="accounts:team_login")
@never_cache
@require_GET
def workers(request):
    require_admin(request.user)
    items = TeamMember.objects.filter(role="worker").select_related("user", "team_record", "department").prefetch_related("expertise_links")
    term = request.GET.get("q", "").strip()[:100]
    if term:
        items = items.filter(Q(user__username__icontains=term) | Q(user__first_name__icontains=term)
            | Q(user__last_name__icontains=term))
    return render(request, "administration/workers.html", {"workers": items, "query": term})


@login_required(login_url="accounts:team_login")
@never_cache
@require_http_methods(["GET", "POST"])
def department_edit(request, department_id):
    if not is_system_administrator(request.user):
        raise PermissionDenied("Department configuration is restricted to System Administrators.")
    if request.method == "GET":
        return redirect("platformadmin:department_edit", department_id=department_id)
    raise PermissionDenied("Department configuration is handled in the System Administrator workspace.")


@login_required(login_url="accounts:team_login")
@never_cache
@require_http_methods(["GET", "POST"])
def geography(request, area_id=None):
    require_admin(request.user)
    if request.method != "GET":
        raise PermissionDenied("Geographic taxonomy is read-only in the COJ Administrator workspace.")
    area = get_object_or_404(GeographicArea, pk=area_id) if area_id else None
    areas = GeographicArea.objects.select_related("parent").annotate(report_count=Count("report_classifications", distinct=True))
    return render(request, "administration/geography_readonly.html", {"areas": areas})


@login_required(login_url="accounts:team_login")
@never_cache
@require_http_methods(["GET", "POST"])
def follow_ups(request, rule_id=None):
    require_admin(request.user)
    if request.method != "GET":
        raise PermissionDenied("Follow-up policy configuration is restricted to System Administrators.")
    rule = get_object_or_404(InternalFollowUpRule, pk=rule_id) if rule_id else None
    rules = InternalFollowUpRule.objects.order_by("category", "priority")
    states = [(report, follow_up_state(report)) for report in Report.objects.exclude(status="resolved").order_by("created_at")[:50]]
    return render(request, "administration/follow_ups_readonly.html", {"rules": rules, "states": states})


@login_required(login_url="accounts:team_login")
@never_cache
@require_http_methods(["GET", "POST"])
def handoffs(request):
    require_admin(request.user)
    form = ExternalHandoffForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            handoff = form.save(commit=False)
            handoff.created_by = handoff.updated_by = request.user
            handoff.save()
            _audit(request.user, "external_handoff", f"Recorded external handoff {handoff.pk} for report {handoff.report.reference_number}.")
        messages.success(request, "Manual external follow-up record saved. No external system was contacted.")
        return redirect("administration:handoffs")
    items = ExternalHandoff.objects.select_related("report", "created_by", "updated_by")
    return render(request, "administration/handoffs.html", {"form": form, "handoffs": items[:100]})


@login_required(login_url="accounts:team_login")
@never_cache
@require_http_methods(["POST"])
def report_department(request, reference):
    require_admin(request.user)
    report = get_object_or_404(Report, reference_number=reference)
    department = get_object_or_404(ServiceDepartment, pk=request.POST.get("department"), is_active=True)
    try:
        assign_report_department(report, department, request.user)
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
    else:
        messages.success(request, f"{report.reference_number} routed to {department.name}.")
    return redirect(safe_next(request, "administration:dashboard"))
