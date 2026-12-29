"""Bounded, privacy-safe request and error observations for the platform console."""
import hashlib
import re
import time

from django.conf import settings
from django.core.exceptions import PermissionDenied, SuspiciousOperation
from django.db import DatabaseError
from django.http import Http404, HttpResponse

from core.models import PlatformErrorEvent, PlatformRequestMetric, PlatformSecurityEvent

_SAFE_ROUTE = re.compile(r"^[A-Za-z0-9:_-]{1,100}$")
_SAFE_EXCEPTION = re.compile(r"^[A-Za-z][A-Za-z0-9]{0,79}$")
_SKIP_ROUTES = {
    "platformadmin:health", "platformadmin:performance", "platformadmin:application_errors",
}


def safe_route_id(request):
    match = getattr(request, "resolver_match", None)
    candidate = getattr(match, "view_name", "") or "unmatched"
    return candidate if _SAFE_ROUTE.fullmatch(candidate) else "unmatched"


def record_security_event(category, outcome, route_id=""):
    if category not in dict(PlatformSecurityEvent.CATEGORIES):
        return
    try:
        PlatformSecurityEvent.objects.create(category=category, outcome=outcome, route_id=route_id[:100])
    except DatabaseError:
        # Security telemetry must not block authentication or reveal DB errors.
        return


class RequestObservationMiddleware:
    """Records route ID, method, status, duration and safe exception class only."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        started = time.perf_counter()
        try:
            response = self.get_response(request)
        except Exception as exc:
            self._record(request, 500, started, exc.__class__.__name__)
            raise
        self._record(request, response.status_code, started,
            "Http5xx" if response.status_code >= 500 else "")
        return response

    def process_exception(self, request, exception):
        # Django DEBUG pages can reveal request metadata and application internals.
        # Platform consoles always receive a sanitized response, regardless of DEBUG.
        if not request.path.startswith("/platform/"):
            return None
        # Let Django retain the correct client-facing status for ordinary access
        # denials, missing records, and malformed requests.
        if isinstance(exception, (PermissionDenied, Http404, SuspiciousOperation)):
            return None
        route_id = safe_route_id(request)
        exception_type = exception.__class__.__name__
        if not _SAFE_EXCEPTION.fullmatch(exception_type):
            exception_type = "ApplicationError"
        fingerprint = hashlib.sha256(f"{route_id}|{exception_type}|500".encode()).hexdigest()
        try:
            PlatformErrorEvent.objects.create(route_id=route_id, exception_type=exception_type,
                status_code=500, fingerprint=fingerprint)
            request._platform_error_captured = True
        except DatabaseError:
            request._platform_error_captured = False
        return HttpResponse("The platform request could not be completed. The sanitized error was recorded when storage was available.",
            status=500, content_type="text/plain; charset=utf-8")

    @staticmethod
    def _record(request, status_code, started, error_type=""):
        if not getattr(settings, "PLATFORM_TELEMETRY_ENABLED", True):
            return
        route_id = safe_route_id(request)
        if route_id in _SKIP_ROUTES or route_id.startswith("staticfiles:"):
            return
        duration_ms = min(2_147_483_647, max(0, round((time.perf_counter() - started) * 1000)))
        method = request.method if request.method in {"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"} else "OTHER"
        try:
            PlatformRequestMetric.objects.create(route_id=route_id, method=method,
                status_code=status_code, duration_ms=duration_ms)
            if error_type and not getattr(request, "_platform_error_captured", False):
                exception_type = error_type
                if not _SAFE_EXCEPTION.fullmatch(exception_type):
                    exception_type = "ApplicationError"
                fingerprint = hashlib.sha256(f"{route_id}|{exception_type}|{status_code}".encode()).hexdigest()
                PlatformErrorEvent.objects.create(route_id=route_id, exception_type=exception_type,
                    status_code=status_code, fingerprint=fingerprint)
        except DatabaseError:
            # Monitoring outages must not turn a successful application response into an error.
            pass
        if (request.method in {"POST", "PUT", "PATCH", "DELETE"}
                and getattr(getattr(request, "resolver_match", None), "namespace", "") == "platformadmin"
                and status_code in {400, 403, 404, 405, 500, 502, 503, 504}):
            try:
                from core.audit import record_platform_audit
                name = getattr(request.resolver_match, "url_name", "") or "platform_operation"
                category = "account" if "account" in name or "access" in name else (
                    "recovery" if name == "recovery" else "privacy" if name in {"governance", "data_governance"} else
                    "release" if name in {"requirements", "compliance"} else
                    "security" if name in {"security", "incidents"} else "configuration")
                failed = status_code >= 500
                record_platform_audit(actor=getattr(request, "user", None), category=category,
                    action="request_failed" if failed else "request_rejected",
                    outcome="failure" if failed else "rejected", resource_type="platform_request",
                    resource_ref=name,
                    summary=("Privileged platform change could not be completed due to a server error."
                        if failed else "Privileged platform change was rejected by validation, authorization, or method checks."))
            except (DatabaseError, ValueError):
                pass
