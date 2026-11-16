from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Case, Count, IntegerField, Q, When
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from core.models import Report
from core.queries import report_queryset
from core.roles import role_for
from core.presentation import detail_context, job_map_data
from .forms import JobFilterForm


@login_required(login_url="accounts:team_login")
@never_cache
@require_GET
def dashboard(request):
    if role_for(request.user) != "worker":
        if role_for(request.user) == "admin":
            return redirect("administration:dashboard")
        raise PermissionDenied("A worker account is required.")
    jobs = report_queryset().filter(assigned_to=request.user)
    counts = jobs.aggregate(total=Count("pk", distinct=True), assigned=Count("pk",filter=Q(status__in=["logged","assigned"]), distinct=True),
        in_progress=Count("pk",filter=Q(status="in_progress"), distinct=True), resolved=Count("pk",filter=Q(status="resolved"), distinct=True))
    filters = JobFilterForm(request.GET)
    status = (filters.cleaned_data.get("status") or "open") if filters.is_valid() else "open"
    term = filters.cleaned_data.get("q", "") if filters.is_valid() else ""
    if term:
        jobs = jobs.filter(Q(title__icontains=term) | Q(address__icontains=term)
            | Q(reference_number__icontains=term) | Q(neighbourhood__icontains=term))
    if status == "open":
        jobs = jobs.exclude(status="resolved")
    elif status in dict(Report.STATUS_CHOICES):
        jobs = jobs.filter(status=status)
    elif status != "all":
        status = "open"
        jobs = jobs.exclude(status="resolved")
    jobs = jobs.annotate(urgency_order=Case(When(priority="high",then=0),When(priority="medium",then=1),When(priority="low",then=2),default=3,output_field=IntegerField())).order_by("urgency_order", "created_at", "pk")
    page = Paginator(jobs,10).get_page(request.GET.get("page"))
    return render(request,"workers/dashboard.html",{"page_obj":page,"counts":counts,"selected_status":status,
        "search_term":term,"job_map_data":job_map_data(page.object_list)})


@login_required(login_url="accounts:team_login")
@never_cache
@require_GET
def job(request, reference):
    if role_for(request.user) != "worker":
        raise PermissionDenied("A worker account is required.")
    # This workspace reveals only the current user's assignment, even though
    # the corresponding community report remains publicly readable.
    issue = get_object_or_404(report_queryset().filter(assigned_to=request.user), reference_number__iexact=reference)
    return render(request, "workers/job_detail.html", {**detail_context(request, issue),
        "job_map_data":job_map_data([issue]), "worker_job":True})
