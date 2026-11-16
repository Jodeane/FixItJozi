from django.urls import path
from . import views
from . import governance

app_name = "platformadmin"
urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("health/", views.health, name="health"),
    path("performance/", views.performance, name="performance"),
    path("application-errors/", views.application_errors, name="application_errors"),
    path("incidents/", views.incidents, name="incidents"),
    path("accounts/", governance.accounts, name="accounts"),
    path("accounts/create/", governance.account_create, name="account_create"),
    path("accounts/<int:user_id>/", governance.account_edit, name="account_edit"),
    path("departments/", governance.departments, name="departments"),
    path("departments/create/", governance.department_create, name="department_create"),
    path("departments/<int:department_id>/", governance.department_edit, name="department_edit"),
    path("teams/", governance.teams, name="teams"),
    path("teams/create/", governance.team_create, name="team_create"),
    path("teams/<int:team_id>/", governance.team_edit, name="team_edit"),
    path("memberships/", governance.memberships, name="memberships"),
    path("geography/", governance.geographic_areas, name="geography"),
    path("geography/<int:area_id>/", governance.geographic_areas, name="geography_edit"),
    path("follow-ups/", governance.follow_ups, name="follow_ups"),
    path("follow-ups/<int:rule_id>/", governance.follow_ups, name="follow_up_edit"),
    path("audit/", views.audit, name="audit"),
    path("security/", views.security, name="security"),
    path("recovery/", views.recovery, name="recovery"),
    path("compliance/", views.compliance, name="compliance"),
    path("about/", views.about, name="about"),
]
