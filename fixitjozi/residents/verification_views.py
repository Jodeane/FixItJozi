from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from core.models import Report
from core.verification import record_observation


@login_required
@require_POST
def verify_issue(request, reference):
    issue = get_object_or_404(Report, reference_number__iexact=reference)
    if request.POST.get("confirmed") not in {"yes", "no"}:
        return HttpResponseBadRequest("Choose whether the issue is still present.")
    try:
        version = int(request.POST.get("resolution_version", ""))
    except (TypeError, ValueError):
        return HttpResponseBadRequest("Review the latest report and try again.")
    try:
        record_observation(issue, request.user, request.POST["confirmed"] == "yes", version)
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
    else:
        messages.success(request, "Your observation is saved. Thank you for checking." if request.POST["confirmed"] == "yes" else "Your observation has been withdrawn.")
    return redirect("report_detail", reference=issue.reference_number)
