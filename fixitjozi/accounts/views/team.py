from datetime import timedelta
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from accounts.forms import TeamLoginForm
from accounts.tokens import clear_cookies, revoke_login, start_login
from core.models import JWTSession, TeamAudit, TeamLoginAttempt, TeamMember
from core.monitoring import record_security_event
from core.audit import record_platform_audit
from core.roles import home_for, is_platform_administrator, role_for


@never_cache
@require_http_methods(["GET", "POST"])
def team_login(request):
    if role_for(request.user) in {"admin", "worker"} or is_platform_administrator(request.user):
        member = getattr(request.user, "team_member", None)
        return redirect("accounts:password" if member and member.must_change_password else home_for(request.user))
    form = TeamLoginForm(request, data=request.POST if request.method == "POST" else None)
    status = 200
    if request.method == "POST":
        now = timezone.now()
        identity = salted_hmac("team-login-name", request.POST.get("username", "").strip().casefold()).hexdigest()
        ip = salted_hmac("team-login-ip", request.META.get("REMOTE_ADDR", "unknown")).hexdigest()
        attempts = TeamLoginAttempt.objects.filter(created_at__gte=now-timedelta(minutes=15))
        if attempts.filter(identity_hash=identity).count() >= 8 or attempts.filter(ip_hash=ip).count() >= 30:
            record_security_event("login_throttled", "rejected", "accounts:team_login")
            form = TeamLoginForm(request)
            form.initial["username"] = request.POST.get("username", "")
            messages.error(request,"Too many sign-in attempts. Try again in 15 minutes.")
            status = 429
        elif form.is_valid():
            user = form.get_user()
            revoke_login(request)
            login(request, user)
            target = request.POST.get("next", "")
            if not url_has_allowed_host_and_scheme(target, {request.get_host()}, require_https=request.is_secure()):
                target = reverse(home_for(user))
            member = getattr(user, "team_member", None)
            if member and member.must_change_password:
                target = reverse("accounts:password")
            return start_login(request, redirect(target), user)
        else:
            TeamLoginAttempt.objects.create(identity_hash=identity, ip_hash=ip)
    return render(request,"accounts/team_login.html",{"form":form, "next":request.POST.get("next") or request.GET.get("next","")},status=status)


@login_required(login_url="accounts:team_login")
@never_cache
@require_http_methods(["GET", "POST"])
def team_password(request):
    if role_for(request.user) not in {"admin","worker"} and not is_platform_administrator(request.user):
        raise PermissionDenied("A team account is required.")
    form = PasswordChangeForm(request.user,request.POST if request.method == "POST" else None)
    member = getattr(request.user,"team_member",None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            user = form.save()
            TeamMember.objects.filter(user=user).update(must_change_password=False)
            JWTSession.objects.filter(user=user,revoked_at__isnull=True).update(revoked_at=timezone.now())
            TeamAudit.objects.create(actor=user,subject=user,action="password_changed",summary="Password changed; existing JWT sessions revoked.")
            record_platform_audit(actor=user, subject=user, category="account", action="password_changed",
                outcome="success", resource_type="account", summary="Password changed and existing JWT sessions revoked.")
        logout(request)
        messages.success(request,"Password updated. Sign in again with your new password.")
        return clear_cookies(redirect("accounts:team_login"))
    return render(request,"accounts/password.html",{"form":form,"initial_change":bool(member and member.must_change_password)})
