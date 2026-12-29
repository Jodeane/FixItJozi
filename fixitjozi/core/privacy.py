"""Small privacy helpers for administrator-facing account labels."""
import re

from core.models import PlatformAdministrator, TeamMember


_PHONE_LIKE = re.compile(r"^\+?[0-9() .-]{8,20}$")


def safe_account_label(user):
    if user is None:
        return "Unavailable"
    username = user.get_username()
    # Resident accounts use phone-based usernames. Do not render those values
    # in audit pages or exports, even if an account has an unusual role flag.
    if _PHONE_LIKE.fullmatch(username or ""):
        return f"Account {user.pk}"
    if user.is_staff or user.is_superuser:
        return username
    try:
        user.team_member
    except TeamMember.DoesNotExist:
        try:
            user.platform_administrator
        except PlatformAdministrator.DoesNotExist:
            return f"Resident account {user.pk}"
    return username
