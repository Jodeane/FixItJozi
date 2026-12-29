"""Cookie-authenticated JSON API shared by every portal, with CSRF-protected writes."""
from functools import wraps
import json
import math
from datetime import timedelta

from django.core.exceptions import ValidationError, PermissionDenied
from django.core.paginator import EmptyPage, Paginator
from django.db import DatabaseError, IntegrityError, connection
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.utils import timezone

from .config import MIDRAND_CENTER
from .forms import ReportForm, StatusUpdateForm, WorkerUpdateForm
from .geocoding import GeocodingBusy, GeocodingError, search_locations, reverse_location
from .models import Report, Vote, ServiceGate, ReportEditReceipt
from .transcription import transcribe, TranscriptionUnavailable
from .roles import role_for, can_work_on
from .queries import filtered_reports, statistics
from .services import apply_staff_update, create_report, profile_for
from .nearby import nearby_reports
from .pulse import pulse_data
from .verification import record_observation, verification_context


def error(code, message, status=400, fields=None):
    body = {"code": code, "message": message}
    if fields is not None:
        body["fields"] = fields
    return JsonResponse({"error": body}, status=status)


def methods(*allowed):
    def decorate(view):
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if request.method not in allowed:
                response = error("method_not_allowed", "This method is not supported.", 405)
                response["Allow"] = ", ".join(allowed)
                return response
            return view(request, *args, **kwargs)
        return wrapped
    return decorate


def body_data(request):
    if request.content_type == "application/json":
        try:
            data = json.loads(request.body)
        except (ValueError, UnicodeError):
            raise ValidationError("Send a valid JSON object.")
        if not isinstance(data, dict) or any(isinstance(value, (dict, list)) for value in data.values()):
            raise ValidationError("Send an object containing simple field values.")
        return data
    return request.POST


def serialize_report(issue, request, detailed=False):
    owner = request.user.is_authenticated and issue.user_id and issue.user.auth_user_id == request.user.pk
    item = {"reference": issue.reference_number, "title": issue.title, "description": issue.description,
        "category": issue.issue_type, "category_label": str(issue.get_issue_type_display()),
        "status": issue.status, "status_label": str(issue.get_status_display()),
        "priority": issue.priority, "neighbourhood": issue.neighbourhood,
        "asset": {"label":issue.asset_label,
            "url":reverse("asset_detail", args=[issue.asset.public_id]) if issue.asset_id else None} if issue.asset_label else None,
        "priority_label": str(issue.get_priority_display()),
        "priority_assessed_at": issue.priority_assessed_at.isoformat() if issue.priority_assessed_at else None,
        "location": {"address": issue.address, "latitude": issue.latitude, "longitude": issue.longitude,
            "accuracy": issue.location_accuracy if issue.latitude is not None and issue.longitude is not None else None},
        "support_count": issue.vote_count if hasattr(issue, "vote_count") else issue.votes.count(),
        "created_at": issue.created_at.isoformat(), "updated_at": issue.updated_at.isoformat(),
        "url": reverse("report_detail", args=[issue.reference_number]),
        "is_owner": bool(owner), "can_edit": bool(owner and issue.status == "logged")}
    if detailed:
        community = verification_context(issue, request.user)
        item["community_verification"] = {"count": community["community_count"],
            "last_seen_at": community["community_last_seen"].isoformat() if community["community_last_seen"] else None,
            "window_days": community["community_window_days"], "confirmed_by_me": bool(community["community_verification"]),
            "can_verify": community["can_community_verify"], "needs_review": community["community_needs_review"],
            "resolution_version": issue.resolution_version}
        confirmation = issue.feedback.filter(user_id=issue.user_id, resolution_version=issue.resolution_version, is_resolved=True).first() if issue.user_id else None
        item.update({"subcategory": issue.subcategory, "assigned_team": issue.assigned_team,
            "resolution": {"version": issue.resolution_version, "resident_confirmed": bool(issue.status == "resolved" and confirmation),
                "confirmed_at": confirmation.updated_at.isoformat() if issue.status == "resolved" and confirmation else None,
                "marked_resolved_at": issue.resolved_at.isoformat() if issue.resolved_at else None},
            "assigned_team_label": str(issue.get_assigned_team_display()) if issue.assigned_team else None,
            "photo_url": issue.photo.url if issue.photo else None,
            "photo_urls": [photo["url"] for photo in issue.evidence_photos], "voice_transcript": issue.voice_transcript,
            "voice_note_url": issue.voice_note.url if issue.voice_note else None,
            "updates": [{"status": update.status, "note": update.note, "kind": update.kind, "photo_url": update.photo.url if update.photo else None,
                "resolution_version": update.resolution_version, "priority": update.priority or None, "created_at": update.created_at.isoformat()}
                for update in issue.updates.all()]})
    return item


@methods("GET")
@never_cache
def session_info(request):
    return JsonResponse({"authenticated": request.user.is_authenticated,
        "account_key": str(request.user.pk) if request.user.is_authenticated else None,
        "authentication": "jwt" if getattr(request, "jwt_session", None) else "session" if request.user.is_authenticated else None,
        "role": role_for(request.user) if request.user.is_authenticated else None,
        "is_staff": request.user.is_authenticated and request.user.is_staff, "csrf_token": get_token(request)})


@methods("GET")
@never_cache
def submission_receipt(request, submission_id):
    if not request.user.is_authenticated:
        return error("authentication_required", "Sign in to check delivery.", 401)
    operation = request.GET.get("operation", "create")
    if operation not in {"create", "edit"}:
        return error("invalid_operation", "Choose create or edit.")
    if operation == "edit":
        receipt = ReportEditReceipt.objects.select_related("report").filter(pk=submission_id, user=request.user,
            report__user__auth_user=request.user).first()
        issue = receipt.report if receipt else None
    else:
        issue = Report.objects.filter(submission_key=submission_id, user__auth_user=request.user).first()
    if not issue:
        return error("not_received", "No receipt is available for this account and submission.", 404)
    return JsonResponse({"received":True, "reference":issue.reference_number,
        "url":reverse("report_detail", args=[issue.reference_number])})


@methods("GET")
def categories(request):
    return JsonResponse({"categories": [{"value": key, "label": str(label)} for key, label in Report.ISSUE_TYPES],
        "statuses": [{"value": key, "label": str(label)} for key, label in Report.STATUS_CHOICES],
        "neighbourhoods": [key for key, label in Report.NEIGHBOURHOODS],
        "map_center": {"latitude": MIDRAND_CENTER[0], "longitude": MIDRAND_CENTER[1]}})


@methods("GET", "POST")
@never_cache
def reports(request):
    if request.method == "POST":
        if not request.user.is_authenticated:
            return error("authentication_required", "Sign in to submit a report.", 401)
        try:
            data = body_data(request).copy()
        except ValidationError as exc:
            return error("invalid_json", exc.messages[0])
        if request.headers.get("Idempotency-Key"):
            data["submission_token"] = request.headers["Idempotency-Key"]
        if "priority" in data:
            return error("admin_priority_required", "Priority is assessed by an administrator after submission.", 403)
        unknown = set(data) - set(ReportForm.Meta.fields) - {"submission_token", "photos", "remove_photos", "csrfmiddlewaretoken", "asset_token"}
        if unknown:
            return error("unknown_fields", "Remove unsupported fields: " + ", ".join(sorted(unknown)))
        form = ReportForm(data, request.FILES)
        if not form.is_valid():
            return error("validation_error", "Check the report fields.", fields=form.errors.get_json_data())
        key = form.cleaned_data.get("submission_token")
        try:
            issue, created = create_report(form, profile_for(request.user), key)
        except ValueError:
            return error("submission_conflict", "This submission key is already in use.", 409)
        except ValidationError as exc:
            return error("asset_unavailable", exc.messages[0], 409)
        except IntegrityError:
            issue = Report.objects.filter(submission_key=key, user__auth_user=request.user).first() if key else None
            if not issue:
                return error("submission_conflict", "The report could not be saved. Please retry.", 409)
            created = False
        response = JsonResponse({"report": serialize_report(issue, request, True)}, status=201 if created else 200)
        response["Location"] = reverse("api_report", args=[issue.reference_number])
        return response
    for parameter, choices in [("category", Report.ISSUE_TYPES), ("status", Report.STATUS_CHOICES), ("neighbourhood", Report.NEIGHBOURHOODS)]:
        if request.GET.get(parameter) and request.GET[parameter] not in dict(choices):
            return error("invalid_filter", f"Choose a valid {parameter}.")
    if request.GET.get("sort") and request.GET["sort"] not in {"newest", "oldest", "votes"}:
        return error("invalid_filter", "Choose newest, oldest or votes for sort.")
    issues = filtered_reports(request.GET)
    if request.GET.get("mine") in {"true", "1"}:
        if not request.user.is_authenticated:
            return error("authentication_required", "Sign in to see your reports.", 401)
        issues = issues.filter(user__auth_user=request.user)
    try:
        page_number, page_size = int(request.GET.get("page", 1)), int(request.GET.get("page_size", 12))
        if page_number < 1 or not 1 <= page_size <= 50:
            raise ValueError
    except ValueError:
        return error("invalid_pagination", "Use a positive page and a page_size between 1 and 50.")
    paginator = Paginator(issues, page_size)
    try:
        page = paginator.page(page_number)
    except EmptyPage:
        return error("page_not_found", "That page does not exist.", 404)
    return JsonResponse({"results": [serialize_report(issue, request) for issue in page],
        "pagination": {"page": page.number, "page_size": page_size, "total": paginator.count,
            "pages": paginator.num_pages, "has_next": page.has_next()}})


@methods("GET")
@never_cache
def report_detail(request, reference):
    issue = Report.objects.select_related("user").filter(reference_number__iexact=reference).first()
    if not issue:
        return error("not_found", "The report was not found.", 404)
    return JsonResponse({"report": serialize_report(issue, request, True)})


@methods("POST")
def support(request, reference):
    if not request.user.is_authenticated:
        return error("authentication_required", "Sign in to support a report.", 401)
    issue = Report.objects.filter(reference_number__iexact=reference).first()
    if not issue:
        return error("not_found", "The report was not found.", 404)
    try:
        data = body_data(request)
    except ValidationError as exc:
        return error("invalid_json", exc.messages[0])
    supported = data.get("supported", True)
    if not isinstance(supported, bool):
        return error("validation_error", "supported must be true or false.")
    profile = profile_for(request.user)
    if supported:
        Vote.objects.get_or_create(report=issue, user=profile)
    else:
        Vote.objects.filter(report=issue, user=profile).delete()
    return JsonResponse({"supported": supported, "support_count": issue.votes.count()})


@methods("PATCH")
def status_update(request, reference):
    if not request.user.is_authenticated:
        return error("authentication_required", "Sign in to update a report.", 401)
    if role_for(request.user) not in {"admin", "worker"}:
        return error("staff_required", "Staff access is required.", 403)
    issue = Report.objects.filter(reference_number__iexact=reference).first()
    if not issue:
        return error("not_found", "The report was not found.", 404)
    if not can_work_on(request.user, issue) or (role_for(request.user) == "worker" and issue.status == "resolved"):
        return error("assignment_required", "Only administrators or the assigned worker can update this report.", 403)
    if request.content_type != "application/json":
        return error("unsupported_media_type", "Use application/json for status updates.", 415)
    try:
        data = body_data(request)
    except ValidationError as exc:
        return error("invalid_json", exc.messages[0])
    if role_for(request.user) == "worker" and "priority" in data:
        return error("admin_priority_required", "Only administrators can assess priority.", 403)
    form = StatusUpdateForm(data) if role_for(request.user) == "admin" else WorkerUpdateForm(data)
    if set(data) - set(form.fields):
        return error("unknown_fields", "Use only: " + ", ".join(form.fields) + ".")
    if not form.is_valid():
        return error("validation_error", "Check the update fields.", fields=form.errors.get_json_data())
    issue = apply_staff_update(issue, form.cleaned_data, request.user)
    return JsonResponse({"report": serialize_report(issue, request, True)})


@methods("POST")
def verify_issue(request, reference):
    if not request.user.is_authenticated:
        return error("authentication_required", "Sign in to add an observation.", 401)
    issue = Report.objects.filter(reference_number__iexact=reference).first()
    if not issue:
        return error("not_found", "The report was not found.", 404)
    if request.content_type != "application/json":
        return error("unsupported_media_type", "Use application/json.", 415)
    try:
        data = body_data(request)
        if set(data) != {"confirmed", "resolution_version"}:
            return error("validation_error", "Send confirmed and resolution_version only.")
        issue = record_observation(issue, request.user, data["confirmed"], data["resolution_version"])
    except PermissionDenied as exc:
        return error("resident_required", str(exc), 403)
    except ValidationError as exc:
        stale = getattr(exc, "code", None) == "stale_repair"
        return error("stale_repair" if stale else "validation_error", exc.messages[0], 409 if stale else 400)
    return JsonResponse({"report": serialize_report(issue, request, True)})


@methods("GET")
def stats(request):
    return JsonResponse(statistics())


@methods("GET")
@never_cache
def locations(request):
    if not request.user.is_authenticated:
        return error("authentication_required", "Sign in to search for a report location.", 401)
    query = request.GET.get("q", "").strip()
    if not 3 <= len(query) <= 180:
        return error("invalid_query", "Enter between 3 and 180 characters.")
    try:
        neighbourhood = request.GET.get("neighbourhood", "")
        if neighbourhood and neighbourhood not in dict(Report.NEIGHBOURHOODS):
            return error("invalid_neighbourhood", "Choose a listed neighbourhood.")
        results = search_locations(query, neighbourhood)
    except GeocodingBusy as exc:
        response = error("search_busy", str(exc), 429)
        response["Retry-After"] = "2"
        return response
    except GeocodingError as exc:
        return error("search_unavailable", str(exc), 503)
    return JsonResponse({"results": results, "attribution": "© OpenStreetMap contributors · Photon"})


@methods("GET")
@never_cache
def location_address(request):
    if not request.user.is_authenticated:
        return error("authentication_required", "Sign in to look up an address.", 401)
    from .config import MIDRAND_BOUNDS
    try:
        lat, lon = float(request.GET.get("latitude", "")), float(request.GET.get("longitude", ""))
        west, south, east, north = MIDRAND_BOUNDS
        if not (math.isfinite(lat) and math.isfinite(lon) and south <= lat <= north and west <= lon <= east):
            raise ValueError
    except (TypeError, ValueError):
        return error("invalid_location", "Select a location around Midrand.")
    try:
        result = reverse_location(lat, lon)
    except GeocodingBusy as exc:
        response = error("search_busy", str(exc), 429)
        response["Retry-After"] = "2"
        return response
    except GeocodingError as exc:
        return error("search_unavailable", str(exc), 503)
    return JsonResponse({"result": result or None, "attribution": "© OpenStreetMap contributors · Photon"})


@methods("GET")
@never_cache
def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})


@methods("POST")
@never_cache
def transcribe_recording(request):
    if not request.user.is_authenticated:
        return error("authentication_required", "Sign in to transcribe a recording.", 401)
    audio = request.FILES.get("audio")
    if not audio or audio.size > 10 * 1024 * 1024:
        return error("invalid_audio", "Send a recording smaller than 10 MB.")
    now = timezone.now()
    gate, _ = ServiceGate.objects.get_or_create(name="transcription", defaults={"next_allowed_at": now})
    if not ServiceGate.objects.filter(pk=gate.pk, next_allowed_at__lte=now).update(next_allowed_at=now + timedelta(seconds=180)):
        response = error("transcription_busy", "Another recording is being transcribed. Try again shortly.", 429)
        response["Retry-After"] = "5"
        return response
    try:
        result = transcribe(audio, request.POST.get("language", ""))
        if not result["transcript"]:
            return error("no_speech", "No clear speech was detected. You can type a transcript or record again.", 422)
        return JsonResponse(result)
    except TranscriptionUnavailable as exc:
        return error("transcription_unavailable", str(exc), 503)
    except ValueError as exc:
        return error("invalid_audio", str(exc), 400)
    except (RuntimeError, OSError):
        return error("transcription_failed", "Transcription could not finish. Your recording is kept; you can type the transcript.", 503)
    finally:
        ServiceGate.objects.filter(pk=gate.pk).update(next_allowed_at=timezone.now() + timedelta(seconds=2))


@methods("GET")
def documentation(request):
    return render(request, "core/api_docs.html")


@methods("GET")
@never_cache
def pulse(request):
    return JsonResponse(pulse_data(request.GET))


@methods("GET")
@never_cache
def nearby(request):
    category = request.GET.get("category", "")
    if category not in dict(Report.ISSUE_TYPES):
        return error("invalid_category", "Choose a valid category.")
    lat, lon = request.GET.get("latitude", ""), request.GET.get("longitude", "")
    neighbourhood = request.GET.get("neighbourhood", "")
    if bool(lat) != bool(lon):
        return error("invalid_location", "Supply both coordinates.")
    if lat and lon:
        try:
            lat, lon = float(lat), float(lon)
            if not (math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError
        except ValueError:
            return error("invalid_location", "Supply valid coordinates.")
    else:
        lat = lon = None
        if neighbourhood not in dict(Report.NEIGHBOURHOODS):
            return error("location_required", "Choose a neighbourhood or add a location pin.")
    matches = nearby_reports(category, lat, lon, neighbourhood, request.GET.get("exclude", ""))
    return JsonResponse({"match_type": "distance" if lat is not None else "neighbourhood", "radius_metres": 150 if lat is not None else None,
        "results": [{**serialize_report(issue, request), "distance_metres": distance,
            "support_url": reverse("api_support", args=[issue.reference_number])} for issue, distance in matches]})
