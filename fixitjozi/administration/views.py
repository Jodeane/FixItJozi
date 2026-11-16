from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import SetPasswordForm
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Case, Count, IntegerField, Q, Value, When
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods
from core.forms import StatusUpdateForm
from core.models import Report, TeamAudit, ServiceDepartment, Team
from core.queries import report_queryset, statistics
from core.roles import assignable_users, role_for, is_system_administrator
from .forms import ReportQueueFilterForm
from .analytics import analytics_data, assignment_scope
from .services import require_admin


@login_required(login_url="accounts:team_login")
@never_cache
@require_GET
def dashboard(request):
    require_admin(request.user)
    stats = statistics()
    type_counts = dict(Report.objects.order_by().values_list("issue_type").annotate(total=Count("pk")))
    categories = [{"label": label, "count": type_counts.get(key, 0),
        "percent": round(type_counts.get(key, 0) / stats["total"] * 100) if stats["total"] else 0} for key, label in Report.ISSUE_TYPES]
    params = request.GET.copy()
    if not params.get("sort"):
        params["sort"] = "newest"
    filter_form = ReportQueueFilterForm(params)
    valid = filter_form.is_valid()
    cleaned = filter_form.cleaned_data if valid else {}
    issues = report_queryset()
    if cleaned.get("q"):
        term = cleaned["q"].strip()
        issues = issues.filter(Q(reference_number__icontains=term) | Q(title__icontains=term)
            | Q(description__icontains=term) | Q(address__icontains=term))
    for key, field in [("status", "status"), ("category", "issue_type"), ("priority", "priority"),
        ("neighbourhood", "neighbourhood"), ("department", "assigned_team")]:
        if cleaned.get(key):
            issues = issues.filter(**{field: cleaned[key]})
    if cleaned.get("service_department"):
        issues = issues.filter(department=cleaned["service_department"])
    if cleaned.get("allocation") == "allocated":
        issues = issues.filter(assignment_scope()).distinct()
    elif cleaned.get("allocation") == "unallocated":
        issues = issues.exclude(assignment_scope()).distinct()
    if cleaned.get("start_date"):
        issues = issues.filter(created_at__date__gte=cleaned["start_date"])
    if cleaned.get("end_date"):
        issues = issues.filter(created_at__date__lte=cleaned["end_date"])
    selected_status = cleaned.get("status", "")
    community_review = request.GET.get("community_review") == "1"
    if community_review:
        issues = issues.filter(status="resolved", community_count__gt=0)
    sort = cleaned.get("sort", "newest")
    if sort == "oldest":
        issues = issues.order_by("created_at", "pk")
    elif sort == "priority":
        issues = issues.annotate(priority_order=Case(When(priority="high", then=Value(0)),
            When(priority="medium", then=Value(1)), When(priority="low", then=Value(2)),
            default=Value(3), output_field=IntegerField())).order_by("priority_order", "-created_at", "-pk")
    return render(request, "administration/dashboard.html", {"stats": stats, "category_stats": categories,
        "command_metrics": analytics_data({"period": "90"}),
        "page_obj": Paginator(issues, 10).get_page(request.GET.get("page")), "status_form": StatusUpdateForm(),
        "filter_form": filter_form,
        "statuses": Report.STATUS_CHOICES, "selected_status": selected_status, "community_review": community_review,
        "staff_members": assignable_users(), "teams": Team.objects.filter(is_active=True).values_list("code", "name"), "priorities": Report.ASSESSED_PRIORITIES,
        "departments": ServiceDepartment.objects.filter(is_active=True).order_by("name")}, status=200 if valid else 400)


@login_required(login_url="accounts:team_login")
@never_cache
@require_http_methods(["GET", "POST"])
def users(request):
    if not is_system_administrator(request.user):
        raise PermissionDenied("Only a System Administrator can manage accounts.")
    if request.method == "GET":
        return redirect("platformadmin:accounts")
    raise PermissionDenied("Account changes are handled in System Administrator governance.")


@login_required(login_url="accounts:team_login")
@never_cache
@require_http_methods(["GET", "POST"])
def edit_user(request, user_id):
    if not is_system_administrator(request.user):
        raise PermissionDenied("Only a System Administrator can manage accounts.")
    if request.method == "GET":
        return redirect("platformadmin:account_edit", user_id=user_id)
    raise PermissionDenied("Account changes are handled in System Administrator governance.")
