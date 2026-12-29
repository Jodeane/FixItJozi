from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone
from core.models import JWTSession, Team, TeamAudit, TeamMember, WorkerExpertise
from core.audit import record_platform_audit
from core.roles import is_coj_administrator, is_system_administrator, apply_role


def require_admin(user):
    if not is_coj_administrator(user):
        raise PermissionDenied("Administrator access is required.")


def require_system_admin(user):
    if not is_system_administrator(user):
        raise PermissionDenied("System Administrator access is required.")


def lock_team_account(actor, target):
    locked = {user.pk:user for user in get_user_model().objects.select_for_update().filter(pk__in=[actor.pk,target.pk]).order_by("pk")}
    acting = locked[actor.pk]
    require_system_admin(acting)
    target = locked[target.pk]
    if target.is_superuser:
        raise PermissionDenied("Django superuser accounts require the documented recovery process.")
    return target


@transaction.atomic
def create_team_account(actor, form):
    require_system_admin(actor)
    user = form.save()
    role = form.cleaned_data["role"]
    team_code = form.cleaned_data["team"]
    team = Team.objects.filter(code=team_code, is_active=True).first() if team_code else None
    TeamMember.objects.create(user=user, role=role, team=team_code,
        team_record=team, department=team.department if team else None, must_change_password=True)
    apply_role(user, role)
    TeamAudit.objects.create(actor=actor, subject=user, action="created",
        summary=f"Created {role} account; team: {team.code if team else 'unassigned'}.")
    record_platform_audit(actor=actor, subject=user, category="account", action="account_created",
        outcome="success", resource_type="staff_account",
        summary="Staff account provisioned with a required first password change.")
    return user


@transaction.atomic
def save_department(actor, form):
    require_system_admin(actor)
    department = form.save()
    TeamAudit.objects.create(actor=actor, action="department_changed",
        summary=f"Saved department configuration {department.code}.")
    record_platform_audit(actor=actor, category="organisation", action="department_saved",
        outcome="success", resource_type="department", summary="Department configuration saved.")
    return department


@transaction.atomic
def save_team(actor, form):
    require_system_admin(actor)
    team = form.save()
    TeamAudit.objects.create(actor=actor, action="team_changed", summary=f"Saved team configuration {team.code}.")
    record_platform_audit(actor=actor, category="organisation", action="team_saved",
        outcome="success", resource_type="team", summary="Team configuration saved.")
    return team


@transaction.atomic
def update_worker_membership(actor, form):
    require_system_admin(actor)
    member = TeamMember.objects.select_for_update().select_related("user").get(pk=form.cleaned_data["member"].pk)
    if member.role != "worker" or member.user.is_superuser or member.user.is_staff or not member.user.is_active:
        raise PermissionDenied("Only an active ordinary worker can be assigned to a team.")
    team = Team.objects.select_for_update().select_related("department").get(
        pk=form.cleaned_data["team"].pk, is_active=True)
    previous_team = member.team_record.code if member.team_record_id else member.team or "unassigned"
    previous_department = member.department.code if member.department_id else "unassigned"
    previous_expertise = sorted(member.expertise_links.values_list("category", flat=True))
    new_expertise = sorted(form.cleaned_data["expertise"])
    member.team = team.code
    member.team_record = team
    member.department = team.department
    member.save(update_fields=["team", "team_record", "department"])
    WorkerExpertise.objects.filter(member=member).delete()
    WorkerExpertise.objects.bulk_create([WorkerExpertise(member=member, category=category)
        for category in form.cleaned_data["expertise"]])
    TeamAudit.objects.create(actor=actor, subject=member.user, action="membership_changed",
        summary=(f"Worker membership: {previous_team}/{previous_department} -> "
            f"{team.code}/{team.department.code if team.department else 'unassigned'}; "
            f"expertise {','.join(previous_expertise) or 'none'} -> {','.join(new_expertise) or 'none'}."))
    record_platform_audit(actor=actor, subject=member.user, category="organisation", action="membership_changed",
        outcome="success", resource_type="worker_membership", summary="Worker team membership and expertise updated.")
    return member


@transaction.atomic
def reset_team_password(actor, target, form):
    require_system_admin(actor)
    if actor.pk == target.pk:
        raise PermissionDenied("Use Change password for your own account.")
    form.user = lock_team_account(actor, target)
    user = form.save()
    TeamMember.objects.get_or_create(user=user, defaults={"role":"admin" if user.is_staff else "worker"})
    TeamMember.objects.filter(user=user).update(must_change_password=True)
    JWTSession.objects.filter(user=user, revoked_at__isnull=True).update(revoked_at=timezone.now())
    TeamAudit.objects.create(actor=actor, subject=user, action="password_reset",
        summary="Initial password reset; account holder must change it at sign-in.")
    record_platform_audit(actor=actor, subject=user, category="account", action="password_reset",
        outcome="success", resource_type="staff_account", summary="Password reset; existing JWT sessions revoked.")


@transaction.atomic
def update_team_account(actor, target, data):
    require_system_admin(actor)
    target = lock_team_account(actor, target)
    if (actor.pk == target.pk or target.is_superuser) and (data["role"] != "admin" or not data["is_active"]):
        raise PermissionDenied("Keep your own administrator access. Superuser access is managed separately.")
    before_role = "admin" if target.is_staff else getattr(getattr(target,"team_member",None),"role","resident")
    previous_member = getattr(target, "team_member", None)
    before_team = previous_member.team if previous_member else "unassigned"
    before_department = previous_member.department.code if previous_member and previous_member.department_id else "unassigned"
    before_active = target.is_active
    for field in ["first_name", "last_name", "email", "is_active"]:
        setattr(target, field, data[field])
    target.save(update_fields=["first_name", "last_name", "email", "is_active"])
    role = data["role"]
    team_code = data["team"]
    team = Team.objects.filter(code=team_code, is_active=True).first() if team_code else None
    TeamMember.objects.update_or_create(user=target, defaults={"role":role,"team":team_code,
        "team_record":team,"department":team.department if team else None})
    apply_role(target, role)
    if role != before_role or target.is_active != before_active:
        JWTSession.objects.filter(user=target, revoked_at__isnull=True).update(revoked_at=timezone.now())
    TeamAudit.objects.create(actor=actor, subject=target, action="updated",
        summary=(f"Role: {before_role} -> {role}; active: {before_active} -> {target.is_active}; "
            f"team: {before_team} -> {team_code or 'unassigned'}; department: {before_department} -> "
            f"{team.department.code if team and team.department else 'unassigned'}."))
    record_platform_audit(actor=actor, subject=target, category="account", action="account_updated",
        outcome="success", resource_type="staff_account", summary="Account role, status, or contact fields updated.")
