from django.urls import path
from core import report_actions
from . import views
from . import insight_views
from . import operations

app_name = "administration"
urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("analytics/", insight_views.analytics, name="analytics"),
    path("analytics/export.csv", insight_views.analytics_export, name="analytics_export"),
    path("assets/", insight_views.assets, name="assets"),
    path("assets/<int:asset_id>/", insight_views.asset_edit, name="asset_edit"),
    path("assets/<int:asset_id>/qr.svg", insight_views.asset_qr, name="asset_qr"),
    path("assets/<int:asset_id>/label/", insight_views.asset_label, name="asset_label"),
    path("users/", views.users, name="users"),
    path("users/<int:user_id>/", views.edit_user, name="edit_user"),
    path("workers/", operations.workers, name="workers"),
    path("departments/", operations.departments, name="departments"),
    path("departments/<int:department_id>/", operations.department_edit, name="department_edit"),
    path("geography/", operations.geography, name="geography"),
    path("geography/<int:area_id>/", operations.geography, name="geography_edit"),
    path("follow-ups/", operations.follow_ups, name="follow_ups"),
    path("follow-ups/<int:rule_id>/", operations.follow_ups, name="follow_up_edit"),
    path("handoffs/", operations.handoffs, name="handoffs"),
    path("reports/<str:reference>/department/", operations.report_department, name="report_department"),
    path("reports/<str:reference>/status/", report_actions.staff_update, {"portal_role":"admin"}, name="progress"),
    path("reports/<str:reference>/repair/", report_actions.repair_evidence, {"portal_role":"admin"}, name="repair"),
]
