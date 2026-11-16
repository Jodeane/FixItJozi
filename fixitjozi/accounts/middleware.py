from django.http import JsonResponse
from django.shortcuts import redirect
from django.urls import reverse


class TeamAccessMiddleware:
    """Require the initial password change even for direct URL/API requests."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        member = getattr(request.user, "team_member", None) if request.user.is_authenticated else None
        allowed = request.path in {reverse("accounts:password"), reverse("accounts:team_login"), reverse("accounts:logout"), "/team/password/", "/team/login/", "/logout/", "/admin/logout/"} or request.path.startswith(("/static/", "/media/"))
        if member and member.must_change_password and not allowed:
            if request.path.startswith("/api/"):
                return JsonResponse({"error": {"code": "password_change_required", "message": "Change your initial password before using the workspace."}},status=403)
            return redirect("accounts:password")
        return self.get_response(request)
