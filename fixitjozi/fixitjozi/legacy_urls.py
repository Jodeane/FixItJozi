"""Previous public URLs and route names remain valid during the portal transition.

New application code uses namespaced URLs. This composition-only module may
import all portals; shared core services never import portal views.
"""
from django.shortcuts import redirect
from django.urls import path
from django.views.decorators.http import require_GET
from accounts import views as accounts
from residents import views as residents
from administration import views as administration
from workers import views as workers
from core import report_actions, views as public
from core.roles import role_for


@require_GET
def dashboard(request):
    role = role_for(request.user)
    if role == "admin":
        return administration.dashboard(request)
    if role == "worker":
        return redirect("workers:dashboard")
    return public.overview(request)


urlpatterns = [
    path("login/", accounts.login_view, name="login"),
    path("logout/", accounts.logout_view, name="logout"),
    path("team/login/", accounts.team_login, name="team_login"),
    path("team/password/", accounts.team_password, name="team_password"),
    path("team/users/", administration.users, name="team_users"),
    path("team/users/<int:user_id>/", administration.edit_user, name="edit_team_user"),
    path("work/", workers.dashboard, name="worker_dashboard"),
    path("home/", residents.home, name="home"),
    path("home/neighbourhood/", residents.save_neighbourhood, name="save_neighbourhood"),
    path("report/", residents.report, name="report"),
    path("dashboard/", dashboard, name="dashboard"),
    path("reports/<str:reference>/edit/", residents.edit_report, name="edit_report"),
    path("reports/<str:reference>/vote/", residents.vote_report, name="vote_report"),
    path("reports/<str:reference>/feedback/", residents.report_feedback, name="report_feedback"),
    path("reports/<str:reference>/status/", report_actions.staff_update, name="staff_update"),
    path("reports/<str:reference>/repair/", report_actions.repair_evidence, name="repair_evidence"),
]
