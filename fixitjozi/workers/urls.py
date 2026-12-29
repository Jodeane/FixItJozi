from django.urls import path
from core import report_actions
from . import views

app_name = "workers"
urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("reports/<str:reference>/", views.job, name="job"),
    path("reports/<str:reference>/status/", report_actions.staff_update, {"portal_role":"worker"}, name="progress"),
    path("reports/<str:reference>/repair/", report_actions.repair_evidence, {"portal_role":"worker"}, name="repair"),
]
