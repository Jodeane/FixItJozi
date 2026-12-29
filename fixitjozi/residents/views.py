import uuid
from django.core.exceptions import ValidationError
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.http import HttpResponseForbidden, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST
from core.forms import ReportForm
from core.locations import area_location
from core.models import Report, ReportUpdate, ResolutionFeedback, UserProfile, Vote, RegisteredAsset, ReportEditReceipt
from core.assets import asset_initial
from core.navigation import safe_next
from core.queries import in_midrand, report_queryset, statistics
from core.roles import home_for, role_for
from core.services import create_report, profile_for
from .forms import NeighbourhoodForm


@require_GET
@never_cache
def home(request):
    if role_for(request.user) in {"admin", "worker"}:
        return redirect(home_for(request.user))
    mine = report_queryset().filter(user__auth_user=request.user) if request.user.is_authenticated else report_queryset().none()
    profile = profile_for(request.user) if request.user.is_authenticated else None
    neighbourhood = profile.neighbourhood if profile else ""
    local = in_midrand(report_queryset())
    if neighbourhood:
        local = local.filter(neighbourhood=neighbourhood)
    my_stats = {"total": mine.count(), "open": mine.exclude(status="resolved").count(),
        "awaiting_confirmation": mine.filter(status="resolved", resident_confirmed=False).count()}
    updates = ReportUpdate.objects.filter(report__user__auth_user=request.user).exclude(actor=request.user).select_related("report").order_by("-created_at", "-pk")[:5] if profile else []
    return render(request, "residents/home.html", {"stats": statistics(), "recent_reports": local[:4], "my_reports": mine,
        "neighbourhood": neighbourhood, "neighbourhood_form": NeighbourhoodForm(initial={"neighbourhood": neighbourhood}),
        "my_stats": my_stats, "recent_updates": updates, "local_open": local.exclude(status="resolved").count()})


@login_required
@require_POST
def save_neighbourhood(request):
    form = NeighbourhoodForm(request.POST)
    if form.is_valid():
        profile = profile_for(request.user)
        profile.neighbourhood = form.cleaned_data["neighbourhood"]
        profile.save(update_fields=["neighbourhood"])
        messages.success(request, _("Your home now shows reports from your chosen neighbourhood."))
    else:
        messages.error(request, _("Choose one of the listed Midrand neighbourhoods."))
    return redirect("residents:home")


@login_required
@never_cache
def report(request):
    preferred = UserProfile.objects.filter(auth_user=request.user).values_list("neighbourhood", flat=True).first() or ""
    initial = {"submission_token":uuid.uuid4(), "neighbourhood":preferred}
    if request.method == "GET" and request.GET.get("asset"):
        try:
            public_id = uuid.UUID(request.GET["asset"])
        except ValueError:
            raise Http404("That registered asset was not found.")
        asset = get_object_or_404(RegisteredAsset, public_id=public_id, is_active=True)
        initial.update(asset_initial(asset))
    form = ReportForm(request.POST if request.method == "POST" else None, request.FILES or None,
        initial=initial)
    if request.method == "POST" and form.is_valid():
        key = form.cleaned_data.get("submission_token")
        issue = None
        try:
            issue, created = create_report(form, profile_for(request.user), key)
        except IntegrityError:
            issue = get_object_or_404(Report, submission_key=key, user__auth_user=request.user)
            created = False
        except ValueError:
            form.add_error(None, _("Start a new report and try again."))
        except ValidationError as exc:
            form.add_error(None, exc)
        if issue:
            messages.success(request, f"Report submitted. Your reference is {issue.reference_number}.")
            return redirect(reverse("report_detail", args=[issue.reference_number])+"?created=1")
    return render(request, "residents/report.html", {"form": form,
        "area_locations": {name: area_location(name) for name, _ in Report.NEIGHBOURHOODS}})


@login_required
@never_cache
def edit_report(request, reference):
    issue = get_object_or_404(Report, reference_number__iexact=reference)
    wants_json = request.headers.get("Accept") == "application/json"
    if not issue.user_id or issue.user.auth_user_id != request.user.pk:
        return HttpResponseForbidden(_("Only the reporting resident can edit this report."))
    key = None
    try:
        key = uuid.UUID(request.POST["submission_token"]) if request.method == "POST" and request.POST.get("submission_token") else None
    except ValueError:
        pass  # The form supplies the field error below.
    def success():
        url = reverse("report_detail", args=[issue.reference_number])
        return JsonResponse({"received":True,"reference":issue.reference_number,"url":url}) if wants_json else redirect(url)
    if key and ReportEditReceipt.objects.filter(pk=key, report=issue, user=request.user).exists():
        return success()
    if issue.status != "logged":
        if wants_json:
            return JsonResponse({"error":{"code":"report_locked","message":"The team is reviewing this report. Its details cannot be edited now."}}, status=409)
        messages.error(request, _("This report is already being reviewed. Contact the project team for a correction."))
        return redirect("report_detail", reference=issue.reference_number)
    form = ReportForm(request.POST if request.method == "POST" else None, request.FILES or None, instance=issue,
        initial={"submission_token":uuid.uuid4()})
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            # Lock and recheck after validation so staff cannot assign during an edit.
            locked = Report.objects.select_for_update().get(pk=issue.pk)
            if key and ReportEditReceipt.objects.filter(pk=key).exists():
                if ReportEditReceipt.objects.filter(pk=key, report=issue, user=request.user).exists():
                    return success()
                return HttpResponseForbidden("Start a fresh edit; this submission key is already in use.")
            if locked.status != "logged":
                if wants_json:
                    return JsonResponse({"error":{"code":"report_locked","message":"The report is already being reviewed. Your local draft is kept."}},status=409)
                return HttpResponseForbidden(_("The report is already being reviewed."))
            # Save only resident-editable fields: an assessment made while this
            # form was being validated must survive the resident's correction.
            edited = form.save(commit=False)
            edited.save(update_fields=[*ReportForm.Meta.fields, "updated_at"])
            form.save_evidence(edited)
            ReportUpdate.objects.create(report=issue, status=issue.status, actor=request.user,
                note="Report details updated by the reporting resident.", kind="edit", resolution_version=issue.resolution_version)
            if key:
                ReportEditReceipt.objects.create(id=key, report=issue, user=request.user)
        messages.success(request, _("Your report changes were saved."))
        return success()
    if request.method == "POST" and wants_json:
        return JsonResponse({"error":{"code":"validation_error","message":"Check the report fields.","fields":form.errors.get_json_data()}},status=400)
    return render(request, "residents/report.html", {"form": form, "editing_report": issue,
        "area_locations": {name: area_location(name) for name, _ in Report.NEIGHBOURHOODS}})


@login_required
@require_POST
def vote_report(request, reference):
    issue = get_object_or_404(Report, reference_number__iexact=reference)
    vote, created = Vote.objects.get_or_create(report=issue, user=profile_for(request.user))
    if not created:
        vote.delete()
    messages.success(request, "Support added to this report." if created else "Your support was removed.")
    return redirect(safe_next(request, "community"))


@login_required
@require_POST
def report_feedback(request, reference):
    with transaction.atomic():
        issue = get_object_or_404(Report.objects.select_for_update().select_related("user"), reference_number__iexact=reference)
        if not issue.user_id or issue.user.auth_user_id != request.user.pk:
            return HttpResponseForbidden(_("Only the resident who submitted this report can confirm its resolution."))
        answer = request.POST.get("is_resolved")
        if answer not in {"yes", "no"} or issue.status != "resolved":
            messages.error(request, _("Feedback is available when a report is marked resolved. Choose yes or no."))
        else:
            if request.POST.get("resolution_version") is not None and request.POST["resolution_version"] != str(issue.resolution_version):
                messages.error(request, _("The repair information has changed. Review the latest evidence before confirming."))
                return redirect("report_detail", reference=issue.reference_number)
            ResolutionFeedback.objects.update_or_create(report=issue, user=issue.user,
                defaults={"is_resolved": answer == "yes", "resolution_version": issue.resolution_version})
            ReportUpdate.objects.create(report=issue, status=issue.status, actor=request.user, kind="confirmation",
                resolution_version=issue.resolution_version,
                note="The reporting resident confirmed the issue is fixed." if answer == "yes" else "The reporting resident says the repair needs more work.")
            if answer == "no":
                issue.status = "in_progress"
                issue.save(update_fields=["status", "updated_at"])
                ReportUpdate.objects.create(report=issue, status="in_progress", actor=request.user, kind="reopened", resolution_version=issue.resolution_version,
                    note="The reporting resident says the issue remains. Reopened for further work.")
            else:
                issue.save(update_fields=["updated_at"])
            messages.success(request, "Thank you. Your confirmation was saved." if answer == "yes" else "Your report was reopened. Your feedback was saved.")
    return redirect("report_detail", reference=issue.reference_number)


@login_required(login_url="accounts:login")
def dashboard(request):
    """The resident portal requires sign-in; the old /home/ welcome stays public."""
    return home(request)
