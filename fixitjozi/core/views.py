"""Public site pages; role-specific screens live in their own Django apps."""
from django.core.paginator import Paginator
from django.db.models import Count
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_GET
from .models import Report, Vote
from .presentation import detail_context
from .pulse import pulse_data
from .queries import filtered_reports, in_midrand, report_queryset, statistics


@require_GET
def landing(request):
    return render(request, "core/landing.html", {"stats": statistics(), "recent_reports": report_queryset()[:3], "categories": Report.ISSUE_TYPES})


@require_GET
def how_it_works(request):
    return render(request, "core/how_it_works.html")


@require_GET
def pulse(request):
    issues = in_midrand(filtered_reports(request.GET))
    return render(request, "core/pulse.html", {"pulse_data": pulse_data(request.GET),
        "page_obj": Paginator(issues, 12).get_page(request.GET.get("page")), "filters": request.GET,
        "categories": Report.ISSUE_TYPES, "statuses": Report.STATUS_CHOICES, "neighbourhoods": Report.NEIGHBOURHOODS})


@require_GET
def report_detail(request, reference):
    issue = get_object_or_404(Report.objects.select_related("user", "user__auth_user", "assigned_to"), reference_number__iexact=reference)
    return render(request, "core/report_detail.html", detail_context(request, issue))


@require_GET
def track(request):
    ref = request.GET.get("ref", "").strip().upper()
    context = {"prefill_ref": ref, "searched": bool(ref), "report": None}
    if ref:
        issue = Report.objects.select_related("user", "assigned_to").filter(reference_number__iexact=ref).first()
        if issue:
            context.update(detail_context(request, issue))
    return render(request, "core/track.html", context)


@require_GET
def track_lookup_api(request):
    ref = request.GET.get("ref", "").strip()
    if not ref:
        return JsonResponse({"found": False, "error": "Enter a reference number."}, status=400)
    issue = Report.objects.filter(reference_number__iexact=ref).first()
    if not issue:
        return JsonResponse({"found": False}, status=404)
    return JsonResponse({"found": True, "ref": issue.reference_number, "title": issue.title,
        "category": issue.get_issue_type_display(), "description": issue.description,
        "location": issue.address or f"{issue.latitude}, {issue.longitude}",
        "date": timezone.localtime(issue.created_at).strftime("%d %B %Y"), "status": issue.status,
        "status_label": issue.get_status_display(), "priority": issue.get_priority_display(),
        "updates": [{"status": item.status, "note": item.note, "date": item.created_at.isoformat()} for item in issue.updates.all()]})


@require_GET
def community(request):
    filters = {key: request.GET.get(key, "").strip() for key in ["q", "category", "status", "sort", "neighbourhood"]}
    all_issues = filtered_reports(filters)
    page = Paginator(all_issues, 12).get_page(request.GET.get("page"))
    voted_ids = list(Vote.objects.filter(user__auth_user=request.user).values_list("report_id", flat=True)) if request.user.is_authenticated else []
    map_reports = [{"title": item.title, "reference_number": item.reference_number, "latitude": item.latitude,
        "longitude": item.longitude, "status": item.get_status_display(), "approximate": item.location_accuracy == "area"} for item in all_issues[:500]
        if item.latitude is not None and item.longitude is not None]
    return render(request, "core/community.html", {"page_obj": page, "filters": filters,
        "categories": Report.ISSUE_TYPES, "statuses": Report.STATUS_CHOICES, "neighbourhoods": Report.NEIGHBOURHOODS,
        "voted_ids": voted_ids, "map_reports": map_reports})


@require_GET
def help_view(request):
    return render(request, "core/help.html")


@require_GET
def overview(request):
    stats = statistics()
    counts = dict(Report.objects.order_by().values_list("issue_type").annotate(total=Count("pk")))
    categories = [{"label":label,"count":counts.get(key,0),"percent":round(counts.get(key,0)/stats["total"]*100) if stats["total"] else 0} for key,label in Report.ISSUE_TYPES]
    return render(request,"core/overview.html",{"stats":stats,"category_stats":categories})
