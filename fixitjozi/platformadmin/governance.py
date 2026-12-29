"""System Administrator account and organisational governance screens."""
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import SetPasswordForm
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, Count
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from administration.forms import (ExternalHandoffForm, GeographicAreaForm, InternalFollowUpRuleForm,
    ServiceDepartmentForm, TeamAccountEditForm, TeamAccountForm, TeamForm, WorkerMembershipForm)
from administration.services import (create_team_account, require_system_admin, reset_team_password,
    save_department, save_team, update_team_account, update_worker_membership)
from core.models import (DepartmentAssignmentAudit, ExternalHandoff, GeographicArea, InternalFollowUpRule,
    PlatformAdministratorAudit, Report, ServiceDepartment, Team, TeamAudit, TeamMember, WorkerExpertise)
from core.roles import is_system_administrator
from core.audit import record_platform_audit
from core.privacy import safe_account_label


def _audit(actor, action, summary):
    TeamAudit.objects.create(actor=actor, action=action, summary=summary)


@login_required(login_url="accounts:team_login")
@never_cache
@require_http_methods(["GET", "POST"])
def accounts(request):
    require_system_admin(request.user)
    form = TeamAccountForm(request.POST if request.method == "POST" else None)
    if request.method == "POST":
        if form.is_valid():
            user = create_team_account(request.user, form)
            messages.success(request, f"Account {user.username} created. The user must change the initial password at sign-in.")
            return redirect("platformadmin:accounts")

    users = get_user_model().objects.select_related("team_member", "team_member__team_record",
        "team_member__department", "platform_administrator").order_by("username")
    query = request.GET.get("q", "").strip()[:120]
    if query:
        # Resident usernames are phone numbers; omit them from directory search.
        residents = Q(is_staff=False, is_superuser=False, platform_administrator__isnull=True, team_member__isnull=True)
        users = users.exclude(residents).filter(Q(username__icontains=query) | Q(first_name__icontains=query)
            | Q(last_name__icontains=query) | Q(email__icontains=query))
    role_filter = request.GET.get("role", "all")
    if role_filter == "system":
        users = users.filter(platform_administrator__is_active=True)
    elif role_filter == "admin":
        users = users.filter(Q(is_staff=True) | Q(is_superuser=True) | Q(team_member__role="admin"))
    elif role_filter == "worker":
        users = users.filter(team_member__role="worker")
    elif role_filter == "resident":
        users = users.filter(is_staff=False, is_superuser=False, platform_administrator__isnull=True).exclude(team_member__isnull=False)
    elif role_filter == "staff":
        users = users.filter(Q(is_staff=True) | Q(is_superuser=True) | Q(team_member__isnull=False)
            | Q(platform_administrator__is_active=True))
    else:
        role_filter = "all"
    status_filter = request.GET.get("status", "all")
    if status_filter == "active":
        users = users.filter(is_active=True)
    elif status_filter == "inactive":
        users = users.filter(is_active=False)
    else:
        status_filter = "all"
    department_filter = request.GET.get("department", "")
    if department_filter.isdigit():
        users = users.filter(team_member__department_id=int(department_filter))
    else:
        department_filter = ""
    team_filter = request.GET.get("team", "")
    if team_filter.isdigit():
        users = users.filter(team_member__team_record_id=int(team_filter))
    else:
        team_filter = ""
    page = Paginator(users, 20).get_page(request.GET.get("page"))
    members = []
    for user in page:
        member = getattr(user, "team_member", None)
        is_system = is_system_administrator(user)
        role = "system" if is_system else "admin" if user.is_superuser or user.is_staff else getattr(member, "role", "resident")
        members.append({"account": user, "role": role,
            "role_label": {"system": "System Administrator", "admin": "COJ Administrator",
                "worker": "Worker", "resident": "Resident"}.get(role, "Resident"),
            "editable": not user.is_superuser and not is_system and (user.is_staff or member is not None),
            "display_name": f"Resident account {user.pk}" if role == "resident" else user.get_full_name() or safe_account_label(user),
            "display_username": "" if role == "resident" else user.get_username(),
        })
    return render(request, "platformadmin/accounts_manage.html", {
        "form": form, "members": members, "query": query, "role_filter": role_filter,
        "status_filter": status_filter, "department_filter": department_filter, "team_filter": team_filter,
        "departments": ServiceDepartment.objects.filter(is_active=True), "teams": Team.objects.filter(is_active=True),
        "page_obj": page,
        "events": TeamAudit.objects.select_related("actor", "subject")[:15],
        "platform_events": PlatformAdministratorAudit.objects.select_related("actor", "subject")[:10],
    }, status=400 if request.method == "POST" and form.errors else 200)


@login_required(login_url="accounts:team_login")
@never_cache
@require_http_methods(["GET", "POST"])
def account_create(request):
    require_system_admin(request.user)
    form = TeamAccountForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        user = create_team_account(request.user, form)
        messages.success(request, f"Account {user.username} created. The user must change the initial password at sign-in.")
        return redirect("platformadmin:accounts")
    return render(request, "platformadmin/account_create.html", {"form": form},
        status=400 if request.method == "POST" and form.errors else 200)


@login_required(login_url="accounts:team_login")
@never_cache
@require_http_methods(["GET", "POST"])
def account_edit(request, user_id):
    require_system_admin(request.user)
    target = get_object_or_404(get_user_model(), pk=user_id)
    if target.is_superuser:
        raise PermissionDenied("Django superuser accounts require the documented recovery process.")
    if is_system_administrator(target):
        raise PermissionDenied("System Administrator membership changes use the audited provisioning command.")
    member = getattr(target, "team_member", None)
    if not target.is_staff and member is None:
        raise PermissionDenied("Resident accounts are read only here; create an authorised staff account separately.")
    reset_action = request.method == "POST" and request.POST.get("action") == "reset_password"
    reset_form = SetPasswordForm(target, request.POST if reset_action else None)
    if reset_action and target.pk == request.user.pk:
        raise PermissionDenied("Use Change password for your own account.")
    if reset_action and reset_form.is_valid():
        if request.POST.get("confirm_password_reset") == "yes":
            reset_team_password(request.user, target, reset_form)
            messages.success(request, "Initial password reset. The account holder must change it at sign-in.")
            return redirect("platformadmin:accounts")
        reset_form.add_error(None, "Confirm that the account holder must change their password and existing sessions will be revoked.")
    initial = {"first_name": target.first_name, "last_name": target.last_name, "email": target.email,
        "role": member.role if member else "admin" if target.is_staff else "worker", "team": member.team if member else "",
        "is_active": target.is_active}
    form = TeamAccountEditForm(request.POST if request.method == "POST" and not reset_action else None, initial=initial)
    if request.method == "POST" and not reset_action and form.is_valid():
        access_changes = (form.cleaned_data["role"] != initial["role"]
            or form.cleaned_data["is_active"] != initial["is_active"])
        if access_changes and request.POST.get("confirm_access_change") != "yes":
            form.add_error(None, "Confirm the role or account-status change. Existing sessions may be revoked.")
        else:
            update_team_account(request.user, target, form.cleaned_data)
            messages.success(request, "Account details and operational role updated.")
            return redirect("platformadmin:accounts")
    active_assignments = Report.objects.filter(assigned_to=target).exclude(status="resolved").count()
    recent_changes = TeamAudit.objects.filter(subject=target).select_related("actor")[:8]
    expertise = WorkerExpertise.objects.filter(member=member).select_related("member") if member else []
    return render(request, "platformadmin/account_edit.html", {
        "form": form, "reset_form": reset_form, "target": target,
        "active_assignments": active_assignments, "recent_changes": recent_changes,
        "expertise": expertise,
    }, status=400 if request.method == "POST" and (form.errors or (reset_action and reset_form.errors)) else 200)


@login_required(login_url="accounts:team_login")
@never_cache
@require_http_methods(["GET", "POST"])
def departments(request):
    require_system_admin(request.user)
    form = ServiceDepartmentForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        department = save_department(request.user, form)
        messages.success(request, f"Department {department.name} saved.")
        return redirect("platformadmin:departments")
    items = ServiceDepartment.objects.annotate(
        worker_count=Count("team_members", filter=Q(team_members__role="worker", team_members__user__is_active=True), distinct=True),
        team_count=Count("teams", filter=Q(teams__is_active=True), distinct=True),
        open_work=Count("reports", filter=~Q(reports__status="resolved"), distinct=True),
    ).prefetch_related("category_links", "teams")
    return render(request, "platformadmin/departments.html", {"form": form, "departments": items},
        status=400 if request.method == "POST" and form.errors else 200)


@login_required(login_url="accounts:team_login")
@never_cache
@require_http_methods(["GET", "POST"])
def department_edit(request, department_id):
    require_system_admin(request.user)
    department = get_object_or_404(ServiceDepartment, pk=department_id)
    was_active = department.is_active
    form = ServiceDepartmentForm(request.POST if request.method == "POST" else None, instance=department)
    if request.method == "POST" and form.is_valid():
        deactivating = was_active and not form.cleaned_data["is_active"]
        if deactivating and request.POST.get("confirm_deactivation") != "yes":
            form.add_error(None, "Confirm department deactivation. This stops new routing to the department; existing reports are preserved.")
        else:
            save_department(request.user, form)
            messages.success(request, "Department details updated.")
            return redirect("platformadmin:departments")
    return render(request, "platformadmin/department_edit.html", {
        "form": form, "department": department,
        "teams": Team.objects.filter(department=department).prefetch_related("category_links", "members__user"),
        "workers": TeamMember.objects.filter(department=department, role="worker").select_related(
            "user", "team_record").prefetch_related("expertise_links"),
    },
        status=400 if request.method == "POST" and form.errors else 200)


@login_required(login_url="accounts:team_login")
@never_cache
@require_http_methods(["GET", "POST"])
def department_create(request):
    require_system_admin(request.user)
    form = ServiceDepartmentForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        department = save_department(request.user, form)
        messages.success(request, f"Department {department.name} created.")
        return redirect("platformadmin:departments")
    return render(request, "platformadmin/department_create.html", {"form": form},
        status=400 if request.method == "POST" and form.errors else 200)


@login_required(login_url="accounts:team_login")
@never_cache
@require_http_methods(["GET", "POST"])
def teams(request, team_id=None):
    require_system_admin(request.user)
    editing = get_object_or_404(Team, pk=team_id) if team_id else None
    form = TeamForm(request.POST if request.method == "POST" and request.POST.get("action") == "save_team" else None,
        instance=editing)
    membership_form = WorkerMembershipForm(request.POST if request.method == "POST" and request.POST.get("action") == "assign_worker" else None)
    if request.method == "POST" and request.POST.get("action") == "save_team" and form.is_valid():
        team = save_team(request.user, form)
        messages.success(request, f"Team {team.name} saved.")
        return redirect("platformadmin:teams")
    if request.method == "POST" and request.POST.get("action") == "assign_worker" and membership_form.is_valid():
        member = membership_form.cleaned_data["member"]
        team = membership_form.cleaned_data["team"]
        moving = member.team_record_id != team.pk
        active_assignments = Report.objects.filter(assigned_to=member.user).exclude(status="resolved").count()
        if moving and active_assignments and request.POST.get("confirm_membership_change") != "yes":
            membership_form.add_error(None, f"This worker has {active_assignments} open report assignment(s). Confirm the team change; report assignments will remain with the worker.")
        else:
            member = update_worker_membership(request.user, membership_form)
            messages.success(request, f"Membership and expertise updated for {member.user.get_username()}.")
            return redirect("platformadmin:teams")
    team_rows = Team.objects.select_related("department").prefetch_related("category_links", "members__user")
    return render(request, "platformadmin/teams.html", {
        "form": form, "membership_form": membership_form, "teams": team_rows,
        "workers": TeamMember.objects.filter(role="worker", user__is_active=True,
            user__is_staff=False, user__is_superuser=False).select_related("user", "team_record", "department"),
        "editing": editing,
    }, status=400 if request.method == "POST" and (form.errors or membership_form.errors) else 200)


@login_required(login_url="accounts:team_login")
@never_cache
@require_http_methods(["GET", "POST"])
def team_edit(request, team_id):
    require_system_admin(request.user)
    team = get_object_or_404(Team, pk=team_id)
    was_active = team.is_active
    form = TeamForm(request.POST if request.method == "POST" else None, instance=team)
    if request.method == "POST" and form.is_valid():
        deactivating = was_active and not form.cleaned_data["is_active"]
        if deactivating and request.POST.get("confirm_deactivation") != "yes":
            form.add_error(None, "Confirm team deactivation. The team will stop receiving new assignments; existing records are preserved.")
        else:
            save_team(request.user, form)
            messages.success(request, f"Team {team.name} updated.")
            return redirect("platformadmin:teams")
    return render(request, "platformadmin/team_edit.html", {
        "form": form, "team": team,
        "members": TeamMember.objects.filter(team_record=team, role="worker").select_related(
            "user", "department").prefetch_related("expertise_links"),
    },
        status=400 if request.method == "POST" and form.errors else 200)


@login_required(login_url="accounts:team_login")
@never_cache
@require_http_methods(["GET", "POST"])
def team_create(request):
    require_system_admin(request.user)
    form = TeamForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        team = save_team(request.user, form)
        messages.success(request, f"Team {team.name} created.")
        return redirect("platformadmin:teams")
    return render(request, "platformadmin/team_create.html", {"form": form},
        status=400 if request.method == "POST" and form.errors else 200)


@login_required(login_url="accounts:team_login")
@never_cache
@require_http_methods(["GET", "POST"])
def memberships(request):
    require_system_admin(request.user)
    membership_form = WorkerMembershipForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and membership_form.is_valid():
        member = membership_form.cleaned_data["member"]
        team = membership_form.cleaned_data["team"]
        moving = member.team_record_id != team.pk
        active_assignments = Report.objects.filter(assigned_to=member.user).exclude(status="resolved").count()
        if moving and active_assignments and request.POST.get("confirm_membership_change") != "yes":
            membership_form.add_error(None, f"This worker has {active_assignments} open report assignment(s). Confirm the team change; report assignments will remain with the worker.")
        else:
            update_worker_membership(request.user, membership_form)
            messages.success(request, f"Membership and expertise updated for {member.user.get_username()}.")
            return redirect("platformadmin:memberships")
    workers = TeamMember.objects.filter(role="worker", user__is_active=True,
        user__is_staff=False, user__is_superuser=False).select_related("user", "team_record", "department").annotate(
            open_assignments=Count("user__assigned_reports", filter=~Q(user__assigned_reports__status="resolved"), distinct=True)
        ).prefetch_related("expertise_links")
    return render(request, "platformadmin/memberships.html", {
        "membership_form": membership_form, "workers": workers,
        "teams": Team.objects.filter(is_active=True).select_related("department"),
    }, status=400 if request.method == "POST" and membership_form.errors else 200)


@login_required(login_url="accounts:team_login")
@never_cache
@require_http_methods(["GET", "POST"])
def geographic_areas(request, area_id=None):
    require_system_admin(request.user)
    area = get_object_or_404(GeographicArea, pk=area_id) if area_id else None
    form = GeographicAreaForm(request.POST if request.method == "POST" else None, instance=area)
    if request.method == "POST" and form.is_valid():
        area = form.save()
        _audit(request.user, "geography_area", f"Saved {area.area_type} area {area.name}.")
        record_platform_audit(actor=request.user, category="organisation", action="geography_saved",
            outcome="success", resource_type="geographic_area", summary="Geographic routing configuration saved.")
        messages.success(request, "Geographic area saved.")
        return redirect("platformadmin:geography")
    areas = GeographicArea.objects.select_related("parent").annotate(
        report_count=Count("report_classifications", distinct=True))
    return render(request, "platformadmin/geography.html", {"form": form, "areas": areas, "editing": area},
        status=400 if request.method == "POST" and form.errors else 200)


@login_required(login_url="accounts:team_login")
@never_cache
@require_http_methods(["GET", "POST"])
def follow_ups(request, rule_id=None):
    require_system_admin(request.user)
    rule = get_object_or_404(InternalFollowUpRule, pk=rule_id) if rule_id else None
    form = InternalFollowUpRuleForm(request.POST if request.method == "POST" else None, instance=rule)
    if request.method == "POST" and form.is_valid():
        form.save()
        _audit(request.user, "followup_rule", "Configured an internal report follow-up target.")
        record_platform_audit(actor=request.user, category="organisation", action="follow_up_saved",
            outcome="success", resource_type="follow_up_rule", summary="Internal follow-up target saved.")
        messages.success(request, "Internal follow-up rule saved.")
        return redirect("platformadmin:follow_ups")
    rules = InternalFollowUpRule.objects.order_by("category", "priority")
    return render(request, "platformadmin/follow_ups.html", {"form": form, "rules": rules, "editing": rule},
        status=400 if request.method == "POST" and form.errors else 200)

