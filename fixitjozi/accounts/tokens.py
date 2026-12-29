"""JWT cookies with strict claims, short access life and server-side revocation."""
from datetime import timedelta
import secrets

import jwt
from django.conf import settings
from django.urls import reverse
from django.contrib.auth import logout
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from core.models import JWTSession

ACCESS_COOKIE = "fixit_access"
REFRESH_COOKIE = "fixit_refresh"


def signing_key():
    return salted_hmac("fixit-jwt", "v1", secret=settings.SECRET_KEY, algorithm="sha256").hexdigest()


def encode(session, kind="access"):
    now = timezone.now()
    expiry = min(session.expires_at, now + timedelta(seconds=settings.JWT_ACCESS_SECONDS)) if kind == "access" else session.expires_at
    return jwt.encode({"sub": str(session.user_id), "sid": str(session.pk), "jti": secrets.token_hex(16),
        "token_type": kind, "iat": now, "exp": expiry, "iss": "fixitjozi", "aud": "fixitjozi-web",
        "auth": session.user.get_session_auth_hash()}, signing_key(), algorithm="HS256")


def decode(token, kind):
    claims = jwt.decode(token, signing_key(), algorithms=["HS256"], issuer="fixitjozi", audience="fixitjozi-web",
        options={"require": ["sub", "sid", "jti", "token_type", "iat", "exp", "iss", "aud", "auth"]})
    if claims["token_type"] != kind:
        raise jwt.InvalidTokenError("Incorrect token type")
    if not all(isinstance(claims[key], str) for key in ["sub", "sid", "jti", "auth"]):
        raise jwt.InvalidTokenError("Incorrect claim types")
    try:
        session = JWTSession.objects.select_related("user").get(pk=claims["sid"], user_id=claims["sub"],
            revoked_at__isnull=True, expires_at__gt=timezone.now(), user__is_active=True)
    except (JWTSession.DoesNotExist, ValidationError, ValueError, TypeError, OverflowError) as exc:
        raise jwt.InvalidTokenError("Session unavailable") from exc
    if not constant_time_compare(claims["auth"], session.user.get_session_auth_hash()):
        raise jwt.InvalidTokenError("Account credentials changed")
    return session


def set_cookie(response, name, token, lifetime):
    response.set_cookie(name, token, max_age=lifetime, httponly=True, secure=not settings.DEBUG, samesite="Lax", path="/")


def start_login(request, response, user):
    session = JWTSession.objects.create(user=user, expires_at=timezone.now() + timedelta(seconds=settings.JWT_REFRESH_SECONDS))
    request.session["jwt_required"] = True
    set_cookie(response, ACCESS_COOKIE, encode(session), settings.JWT_ACCESS_SECONDS)
    set_cookie(response, REFRESH_COOKIE, encode(session, "refresh"), settings.JWT_REFRESH_SECONDS)
    return response


def clear_cookies(response):
    response.delete_cookie(ACCESS_COOKIE, samesite="Lax", path="/")
    response.delete_cookie(REFRESH_COOKIE, samesite="Lax", path="/")
    return response


def revoke_login(request):
    session = getattr(request, "jwt_session", None)
    if session is None:
        for name, kind in [(ACCESS_COOKIE, "access"), (REFRESH_COOKIE, "refresh")]:
            try:
                session = decode(request.COOKIES.get(name), kind)
                break
            except (jwt.InvalidTokenError, TypeError):
                continue
    if session:
        JWTSession.objects.filter(pk=session.pk).update(revoked_at=timezone.now())


class JWTAuthenticationMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        access = request.COOKIES.get(ACCESS_COOKIE)
        refresh = request.COOKIES.get(REFRESH_COOKIE)
        renew = None
        invalid = False
        # Django admin retains its own staff session and permissions.
        staff_session = request.user.is_authenticated and request.user.is_staff and not request.session.get("jwt_required")
        if not staff_session and (access or refresh or request.session.get("jwt_required")):
            try:
                try:
                    session = decode(access, "access") if access else None
                except jwt.ExpiredSignatureError:
                    session = None
                if session is None:
                    session = decode(refresh, "refresh")
                    renew = encode(session)
                request.jwt_session = session
                request.user = session.user
            except (jwt.InvalidTokenError, TypeError):
                invalid = True
                if request.session.get("jwt_required"):
                    logout(request)
                request.user = AnonymousUser()
        response = self.get_response(request)
        if request.path == "/admin/logout/" and request.method == "POST" and response.status_code < 400:
            revoke_login(request)
            response.set_cookie("fixit_offline_logout",secrets.token_hex(16),secure=not settings.DEBUG,samesite="Lax")
            return clear_cookies(response)
        if request.path in {reverse("accounts:logout"), "/logout/"}:
            if request.method == "POST" and response.status_code < 400:
                response.set_cookie("fixit_offline_logout",secrets.token_hex(16),secure=not settings.DEBUG,samesite="Lax")
            return response
        if invalid and ACCESS_COOKIE not in response.cookies:
            clear_cookies(response)
        elif renew and ACCESS_COOKIE not in response.cookies:
            set_cookie(response, ACCESS_COOKIE, renew, settings.JWT_ACCESS_SECONDS)
        return response
