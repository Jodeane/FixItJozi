from datetime import timedelta
import secrets
from urllib.parse import urlencode
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.hashers import check_password, make_password
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from accounts.forms import OTPForm, PhoneForm
from accounts.tokens import clear_cookies, revoke_login, start_login
from core.models import OTP, UserProfile
from core.monitoring import record_security_event
from core.navigation import safe_next
from core.services import DeliveryError, deliver_otp


def login_redirect(request, error=""):
    if error:
        request.session["login_error"] = error
    return redirect(reverse("accounts:login") + "?" + urlencode({"next": safe_next(request)}))


@never_cache
def login_view(request):
    if request.user.is_authenticated:
        return redirect(safe_next(request))
    phone_form = PhoneForm(initial={"phone": request.session.get("login_phone", "")})
    otp_form = OTPForm()
    pending_id = request.session.get("pending_otp_id")
    pending = OTP.objects.filter(pk=pending_id, session_key=request.session.session_key).first() if pending_id else None
    if request.method == "POST":
        action = request.POST.get("action", "send")
        if action == "change":
            if pending:
                OTP.objects.filter(pk=pending.pk).update(is_verified=True, verification_status="invalidated")
            request.session.pop("pending_otp_id", None)
            return login_redirect(request)
        if action in {"send", "resend"}:
            phone_form = PhoneForm({"phone": pending.phone} if action == "resend" and pending else request.POST)
            if phone_form.is_valid():
                phone = phone_form.cleaned_data["phone"]
                request.session["login_phone"] = phone
                now = timezone.now()
                recent = OTP.objects.filter(phone=phone).order_by("-created_at").first()
                hourly = OTP.objects.filter(created_at__gte=now-timedelta(hours=1))
                ip_hash = salted_hmac("otp-ip", request.META.get("REMOTE_ADDR", "unknown"), algorithm="sha256").hexdigest()
                if recent and (now-recent.created_at).total_seconds() < settings.OTP_RESEND_SECONDS:
                    record_security_event("otp_throttled", "rejected", "accounts:login")
                    return login_redirect(request, _("Please wait 60 seconds before requesting another code."))
                if hourly.filter(phone=phone).count() >= settings.OTP_MAX_SENDS_PER_HOUR or hourly.filter(request_ip_hash=ip_hash).count() >= settings.OTP_MAX_SENDS_PER_IP:
                    record_security_event("otp_throttled", "rejected", "accounts:login")
                    return login_redirect(request, _("Too many code requests. Please try again in an hour."))
                if not request.session.session_key:
                    request.session.create()
                code = f"{secrets.randbelow(1000000):06d}"
                try:
                    with transaction.atomic():
                        OTP.objects.filter(phone=phone, is_verified=False).update(is_verified=True, verification_status="invalidated")
                        pending = OTP.objects.create(phone=phone, code=make_password(code), session_key=request.session.session_key, request_ip_hash=ip_hash)
                        deliver_otp(phone, code)
                except (ImproperlyConfigured, DeliveryError):
                    record_security_event("otp_delivery_unavailable", "unavailable", "accounts:login")
                    return login_redirect(request, _("Code delivery is unavailable. Please try again later or contact the app administrator."))
                request.session["pending_otp_id"] = pending.pk
                return login_redirect(request)
        elif action == "verify":
            otp_form = OTPForm(request.POST)
            if not pending:
                return login_redirect(request, _("Request a new code in this browser first."))
            if not otp_form.is_valid():
                return login_redirect(request, _("Enter the six-digit verification code."))
            with transaction.atomic():
                pending = OTP.objects.select_for_update().get(pk=pending.pk)
                expired = timezone.now() >= pending.created_at + timedelta(seconds=settings.OTP_TTL_SECONDS)
                if pending.is_verified or expired or pending.attempts >= settings.OTP_MAX_ATTEMPTS:
                    if not pending.is_verified and (expired or pending.attempts >= settings.OTP_MAX_ATTEMPTS):
                        pending.is_verified = True
                        pending.verification_status = "invalidated"
                        pending.save(update_fields=["is_verified", "verification_status"])
                    return login_redirect(request, _("This code has expired or is no longer valid. Request a new code."))
                pending.attempts += 1
                pending.save(update_fields=["attempts"])
                if not check_password(otp_form.cleaned_data["code"], pending.code):
                    record_security_event("otp_verification_rejected", "rejected", "accounts:login")
                    return login_redirect(request, _("That code is incorrect. Check the code and try again."))
                profile = UserProfile.objects.select_related("auth_user").filter(phone=pending.phone).first()
                user = profile.auth_user if profile and profile.auth_user_id else None
                if user is None:
                    user, created = get_user_model().objects.get_or_create(username=pending.phone)
                    if created:
                        user.set_unusable_password()
                        user.save(update_fields=["password"])
                    if profile:
                        profile.auth_user = user
                        profile.save(update_fields=["auth_user"])
                    else:
                        UserProfile.objects.create(phone=pending.phone, auth_user=user)
                if not user.is_active:
                    return login_redirect(request, _("This account is inactive. Contact the app administrator."))
                pending.is_verified = True
                pending.verification_status = "verified"
                pending.save(update_fields=["is_verified", "verification_status"])
                target = safe_next(request)
                login(request, user, backend="django.contrib.auth.backends.ModelBackend")
                for key in ["pending_otp_id", "login_phone", "login_error"]:
                    request.session.pop(key, None)
                messages.success(request, _("You are signed in. Welcome to FixIt Jozi."))
                return start_login(request, redirect(target), user)
        else:
            phone_form = PhoneForm(request.POST)
            phone_form.is_valid()
            phone_form.add_error(None, _("Choose a valid sign-in action."))
    cooldown = max(0, settings.OTP_RESEND_SECONDS-int((timezone.now()-pending.created_at).total_seconds())) if pending else 0
    return render(request, "accounts/login.html", {"phone_form": phone_form, "otp_form": otp_form,
        "pending": bool(pending), "masked_phone": pending.phone[:3]+" ***** "+pending.phone[-4:] if pending else "",
        "code_expires_at": (pending.created_at + timedelta(seconds=settings.OTP_TTL_SECONDS)).isoformat() if pending else "",
        "cooldown_seconds": cooldown,
        "login_error": request.session.pop("login_error", ""), "next": safe_next(request)})


@require_POST
def logout_view(request):
    revoke_login(request)
    logout(request)
    messages.success(request, _("You have been signed out."))
    return clear_cookies(redirect("landing"))
