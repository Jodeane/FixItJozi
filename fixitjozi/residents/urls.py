from django.urls import path
from . import views
from .verification_views import verify_issue

app_name = "residents"
urlpatterns = [
    path("", views.dashboard, name="home"),
    path("neighbourhood/", views.save_neighbourhood, name="save_neighbourhood"),
    path("report/", views.report, name="report"),
    path("reports/<str:reference>/edit/", views.edit_report, name="edit_report"),
    path("reports/<str:reference>/support/", views.vote_report, name="vote_report"),
    path("reports/<str:reference>/feedback/", views.report_feedback, name="report_feedback"),
    path("reports/<str:reference>/verify/", verify_issue, name="verify_issue"),
]
