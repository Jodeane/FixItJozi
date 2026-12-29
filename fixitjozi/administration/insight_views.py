from django.contrib import messages
import csv
from datetime import datetime, timedelta
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from core.assets import qr_svg
from core.models import RegisteredAsset
from .analytics import analytics_data, report_scope
from .forms import AnalyticsFilterForm, AssetForm
from .services import require_admin


@login_required(login_url="accounts:team_login")
@never_cache
@require_GET
def analytics(request):
    require_admin(request.user)
    params = request.GET.copy()
    if not params.get("period"):
        params["period"] = "90"
    form = AnalyticsFilterForm(params)
    valid = form.is_valid()
    data = analytics_data(form.cleaned_data) if valid else None
    return render(request, "administration/analytics.html", {"filter_form":form, "metrics":data}, status=200 if valid else 400)


@login_required(login_url="accounts:team_login")
@never_cache
@require_GET
def analytics_export(request):
    require_admin(request.user)
    params = request.GET.copy()
    if not params.get("period"):
        params["period"] = "90"
    form = AnalyticsFilterForm(params)
    if not form.is_valid():
        return HttpResponse("Correct the analytics filters before exporting.", status=400, content_type="text/plain")
    filters = form.cleaned_data
    now = timezone.now()
    metrics = analytics_data(filters, now)
    period = filters.get("period") or "90"
    start = None if period == "all" else now - timedelta(days=int(period))
    if filters.get("start_date"):
        start = timezone.make_aware(datetime.combine(filters["start_date"], datetime.min.time()))
    end = (timezone.make_aware(datetime.combine(filters["end_date"], datetime.min.time()))
        + timedelta(days=1)) if filters.get("end_date") else None
    rows = report_scope(filters, now)
    if start:
        rows = rows.filter(created_at__gte=start)
    if end:
        rows = rows.filter(created_at__lt=end)
    rows = rows.select_related("assigned_to").order_by("created_at", "pk")
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="fixitjozi-operational-report.csv"'
    writer = csv.writer(response)
    writer.writerow(["FixIt Jozi demonstration export; not an official COJ report"])
    writer.writerow(["Filters", "; ".join(f"{key}={value}" for key, value in filters.items() if value)])
    writer.writerow(["Metric", "Value", "Definition"])
    writer.writerow(["Total recorded", metrics["total"], "All records matching current dimensions."])
    writer.writerow(["New in selected period", metrics["incoming"], "Created within the selected period and dimensions."])
    writer.writerow(["Current open workload", metrics["open_total"], "Currently unresolved records, regardless of creation date."])
    writer.writerow(["Staff marked resolved", metrics["resolved_current"], "Records currently in the staff-resolved state; this does not imply resident confirmation."])
    writer.writerow(["Resident confirmed", metrics["confirmed_total"], "Positive confirmation by the original reporter for the current resolution version."])
    writer.writerow(["Reopened", metrics["reopened_total"], "Currently open records with a recorded reopen event."])
    writer.writerow(["Allocated open work", metrics["allocated_total"], "Open records assigned to an active worker or a responsible team."])
    writer.writerow(["Unallocated open work", metrics["unassigned"], "Open records without an active worker or responsible team."])
    writer.writerow(["Awaiting assessment", metrics["awaiting_assessment"], "Open records whose priority remains unreviewed."])
    writer.writerow(["Requiring follow-up", metrics["follow_up_total"], "Open and unassessed, unallocated or carrying a current community observation; internal review only."])
    writer.writerow(["High-priority unresolved", metrics["high_open"], "Currently open records assessed High."])
    writer.writerow(["Mean resolution hours", metrics["mean_hours"] if metrics["mean_hours"] is not None else "", "Mean elapsed time to latest staff resolution for valid currently resolved records in period."])
    writer.writerow(["Median resolution hours", metrics["median_hours"] if metrics["median_hours"] is not None else "", "Median elapsed time to latest staff resolution for valid currently resolved records in period."])
    writer.writerow([])
    writer.writerow(["Reference", "Category", "Status", "Priority", "Neighbourhood", "Responsible team", "Allocation", "Created at", "Staff resolved at", "Open age days"])
    for issue in rows:
        allocated = bool((issue.assigned_to_id and issue.assigned_to.is_active and
            getattr(getattr(issue.assigned_to, "team_member", None), "role", "") == "worker") or issue.assigned_team)
        writer.writerow([issue.reference_number, issue.get_issue_type_display(), issue.get_status_display(),
            issue.get_priority_display(), issue.neighbourhood or "Area not recorded", issue.get_assigned_team_display() if issue.assigned_team else "Team not assigned",
            "Allocated" if allocated else "Unallocated", issue.created_at.isoformat(), issue.resolved_at.isoformat() if issue.resolved_at else "",
            (now - issue.created_at).days if issue.status != "resolved" else ""])
    return response


@login_required(login_url="accounts:team_login")
@never_cache
@require_http_methods(["GET", "POST"])
def assets(request):
    require_admin(request.user)
    form = AssetForm(request.POST if request.method == "POST" else None, initial={"is_active":True})
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            asset = form.save(commit=False)
            asset.created_by = asset.updated_by = request.user
            asset.save()
        messages.success(request, "Asset registered. Its QR label is ready.")
        return redirect("administration:asset_edit", asset_id=asset.pk)
    term = request.GET.get("q", "").strip()[:120]
    items = RegisteredAsset.objects.all()
    if term:
        items = items.filter(Q(code__icontains=term) | Q(name__icontains=term) | Q(address__icontains=term))
    return render(request, "administration/assets.html", {"asset_form":form,
        "page_obj":Paginator(items, 12).get_page(request.GET.get("page")), "search_term":term})


@login_required(login_url="accounts:team_login")
@never_cache
@require_http_methods(["GET", "POST"])
def asset_edit(request, asset_id):
    require_admin(request.user)
    asset = get_object_or_404(RegisteredAsset, pk=asset_id)
    form = AssetForm(request.POST if request.method == "POST" else None, instance=asset)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            asset = form.save(commit=False)
            asset.updated_by = request.user
            asset.save()
        messages.success(request, "Asset updated. Existing reports keep their saved identity and location.")
        return redirect("administration:asset_edit", asset_id=asset.pk)
    return render(request, "administration/asset_edit.html", {"asset_form":form, "asset":asset,
        "asset_url":request.build_absolute_uri(reverse("asset_detail", args=[asset.public_id]))})


@login_required(login_url="accounts:team_login")
@never_cache
@require_GET
def asset_qr(request, asset_id):
    require_admin(request.user)
    asset = get_object_or_404(RegisteredAsset, pk=asset_id)
    url = request.build_absolute_uri(reverse("asset_detail", args=[asset.public_id]))
    response = HttpResponse(qr_svg(url), content_type="image/svg+xml")
    if request.GET.get("download") == "1":
        # The filename is based on the numeric database key, never user text.
        response["Content-Disposition"] = f'attachment; filename="fixit-asset-{asset.pk}.svg"'
    return response


@login_required(login_url="accounts:team_login")
@never_cache
@require_GET
def asset_label(request, asset_id):
    require_admin(request.user)
    asset = get_object_or_404(RegisteredAsset, pk=asset_id)
    return render(request, "administration/asset_label.html", {"asset":asset,
        "asset_url":request.build_absolute_uri(reverse("asset_detail", args=[asset.public_id]))})
