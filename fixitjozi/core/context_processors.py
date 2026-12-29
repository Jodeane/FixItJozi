from django.utils.translation import get_language
from .languages import LANGUAGE_OPTIONS
from .roles import role_for, home_for, is_platform_administrator, is_system_administrator


def language_options(request):
    code = (get_language() or "en").split("-")[0]
    role = role_for(request.user)
    portal = {"admin":"administration/base.html", "worker":"workers/base.html", "resident":"residents/base.html"}
    platform_admin = is_platform_administrator(request.user)
    return {"account_role": role, "is_team_admin": role == "admin", "is_worker": role == "worker",
        "is_platform_admin": platform_admin, "is_system_admin": is_system_administrator(request.user), "team_home": home_for(request.user),
        "portal_base_template": portal[role] if request.user.is_authenticated else "core/base.html", "language_options": LANGUAGE_OPTIONS,
        "progress_route": "administration:progress" if role == "admin" else "workers:progress",
        "repair_route": "administration:repair" if role == "admin" else "workers:repair",
        "selected_language": next((language for language in LANGUAGE_OPTIONS if language["code"] == code), LANGUAGE_OPTIONS[0])}
