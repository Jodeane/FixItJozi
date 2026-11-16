"""Shared account views, separated into resident OTP and team credentials."""
from .resident import login_view, logout_view
from .team import team_login, team_password
