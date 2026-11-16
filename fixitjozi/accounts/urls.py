from django.urls import path
from . import views

app_name = "accounts"
urlpatterns = [
    path("login/", views.login_view, name="login"),
    path("team/login/", views.team_login, name="team_login"),
    path("password/", views.team_password, name="password"),
    path("logout/", views.logout_view, name="logout"),
]
