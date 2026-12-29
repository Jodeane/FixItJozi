"""One policy for team navigation, form choices and report mutations."""
from django.db.models import Q
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from .models import PlatformAdministrator


def role_for(user):
    if not user.is_authenticated or not user.is_active:
        return "resident"
    # Existing Django staff retain their established administrator access.
    if user.is_superuser or user.is_staff:
        return "admin"
    member = getattr(user, "team_member", None)
    return "worker" if member and member.role == "worker" else "resident"


def is_coj_administrator(user):
    """Operational report access; Django staff compatibility is deliberate."""
    return role_for(user) == "admin"


def is_system_administrator(user):
    """Explicit identity-governance access, never inferred from Django flags."""
    return is_platform_administrator(user)


def can_manage_accounts(user):
    return is_system_administrator(user)


def can_manage_teams(user):
    return is_system_administrator(user)


def can_assign_reports(user):
    return is_coj_administrator(user)


def can_assess_priority(user):
    return is_coj_administrator(user)


def can_view_platform_health(user):
    return is_system_administrator(user)


def can_work_on(user, report):
    role = role_for(user)
    return role == "admin" or (role == "worker" and report.assigned_to_id == user.pk)


def team_users():
    return get_user_model().objects.filter(Q(is_staff=True) | Q(team_member__role__in=["admin", "worker"])).distinct()


def assignable_users():
    return get_user_model().objects.filter(is_active=True, is_staff=False, is_superuser=False,
        team_member__role="worker").filter(Q(team_member__team_record__isnull=True)
        | Q(team_member__team_record__is_active=True)).order_by("first_name", "username")


def home_for(user):
    if is_system_administrator(user):
        return "platformadmin:dashboard"
    return {"admin": "administration:dashboard", "worker": "workers:dashboard"}.get(role_for(user), "residents:home")


def is_platform_administrator(user):
    """Backward-compatible name for explicit System Administrator membership."""
    if not getattr(user, "is_authenticated", False) or not getattr(user, "is_active", False):
        return False
    try:
        return user.platform_administrator.is_active
    except PlatformAdministrator.DoesNotExist:
        return False


def is_system_administrator(user):
    """Technical and identity-governance access; never inferred from Django flags."""
    return is_platform_administrator(user)


def apply_role(user, role):
    """Only call from System Administrator governance or the local setup command."""
    user.is_staff = role == "admin"
    user.save(update_fields=["is_staff"])
    administrators, _ = Group.objects.get_or_create(name="FixIt Administrators")
    workers, _ = Group.objects.get_or_create(name="FixIt Workers")
    administrators.permissions.set(Permission.objects.filter(content_type__app_label="core", codename__in=[
        "view_report", "change_report", "view_reportupdate", "view_userprofile", "view_resolutionfeedback",
        "view_vote", "view_teammember", "view_teamaudit"]))
    user.groups.remove(administrators, workers)
    user.groups.add(administrators if role == "admin" else workers)
