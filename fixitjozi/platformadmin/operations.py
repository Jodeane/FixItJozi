"""Evidence-led Platform Administrator workflows for recovery, privacy and access review."""
import json
from datetime import timedelta
from pathlib import Path

from django import forms
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from core.audit import record_platform_audit
from core.privacy import safe_account_label
from core.models import (PlatformAuditEvent, PlatformDataCategory, PlatformDataSubjectRequest,
    PlatformDispositionCandidate, PlatformEvidenceRecord, PlatformPreservationHold,
    PlatformPrivacyAssessment, PlatformRecoveryEvidence, PlatformRetentionRule,
    PlatformSecurityReview, PlatformAdministratorAudit, TeamAudit, TeamMember)
from core.roles import is_platform_administrator
from .forms import (DataCategoryForm, DataSubjectRequestForm, EvidenceRecordForm, EvidenceReviewForm,
    DataSubjectRequestUpdateForm, DispositionCandidateForm, PreservationHoldForm,
    PrivacyAssessmentForm, RecoveryEvidenceForm, ReleasePreservationHoldForm,
    RetentionRuleForm)

RELEASE_CHECKS = [
    ("system_check", "Django system check"), ("role_matrix", "Role and route matrix"),
    ("privacy_review", "Monitoring and audit privacy review"), ("accessibility_review", "Accessibility review"),
    ("recovery_test", "Backup and restore verification"), ("retention_review", "Approved retention schedule"),
]
REQUEST_TRANSITIONS = {
    "received": {"in_review", "awaiting_information", "completed", "declined"},
    "in_review": {"awaiting_information", "completed", "declined"},
    "awaiting_information": {"in_review", "completed", "declined"},
    "completed": set(),
    "declined": set(),
}


def _require_platform(view):
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("accounts:team_login")
        if not is_platform_administrator(request.user):
            raise PermissionDenied("System Administrator access is required.")
        return view(request, *args, **kwargs)
    wrapped.__name__ = view.__name__
    wrapped.__doc__ = view.__doc__
    return wrapped


@require_GET
@_require_platform
@never_cache
def governance(request):
    return render(request, "platformadmin/governance.html", {
        "retention_count": PlatformRetentionRule.objects.count(),
        "unapproved_retention": sum(not rule.is_approved for rule in PlatformRetentionRule.objects.all()),
        "data_category_count": PlatformDataCategory.objects.count(),
        "privacy_request_count": PlatformDataSubjectRequest.objects.count(),
        "privacy_assessment_count": PlatformPrivacyAssessment.objects.count(),
        "unknown_policy": not PlatformRetentionRule.objects.exists(),
    })


@require_GET
@_require_platform
@never_cache
def access_review(request):
    User = get_user_model()
    users = User.objects.select_related("team_member", "team_member__team_record",
        "team_member__department", "platform_administrator").order_by("username")
    role = request.GET.get("role", "all")
    if role == "system":
        users = users.filter(platform_administrator__is_active=True)
    elif role == "admin":
        users = users.filter(is_staff=True, is_superuser=False)
    elif role == "worker":
        users = users.filter(team_member__role="worker")
    elif role == "resident":
        users = users.filter(is_staff=False, is_superuser=False, platform_administrator__isnull=True).exclude(team_member__isnull=False)
    else:
        role = "all"
    status = request.GET.get("status", "all")
    if status == "active":
        users = users.filter(is_active=True)
    elif status == "inactive":
        users = users.filter(is_active=False)
    else:
        status = "all"
    page = Paginator(users, 50).get_page(request.GET.get("page"))
    user_ids = [user.pk for user in page.object_list]
    history = {user_id: 0 for user_id in user_ids}
    history_sources = (
        (PlatformAuditEvent.objects.filter(actor_id__in=user_ids), "actor_id"),
        (PlatformAuditEvent.objects.filter(subject_id__in=user_ids), "subject_id"),
        (PlatformAdministratorAudit.objects.filter(actor_id__in=user_ids), "actor_id"),
        (PlatformAdministratorAudit.objects.filter(subject_id__in=user_ids), "subject_id"),
        (TeamAudit.objects.filter(actor_id__in=user_ids), "actor_id"),
        (TeamAudit.objects.filter(subject_id__in=user_ids), "subject_id"),
    )
    for queryset, field in history_sources:
        for item in queryset.values(field).annotate(total=Count("pk")):
            history[item[field]] = history.get(item[field], 0) + item["total"]
    rows = []
    for user in page:
        member = getattr(user, "team_member", None)
        platform = getattr(user, "platform_administrator", None)
        roles = []
        if user.is_superuser or user.is_staff or (member and member.role == "admin"):
            roles.append("COJ Administrator" if not user.is_superuser else "Django superuser")
        elif member and member.role == "worker":
            roles.append("Worker")
        elif not member and not user.is_staff and not user.is_superuser and not platform:
            roles.append("Resident")
        if platform and platform.is_active:
            roles.append("System Administrator")
        elif platform:
            roles.append("System Administrator membership (inactive)")
        is_resident = not user.is_staff and not user.is_superuser and not platform and not member
        rows.append({"user": user, "roles": roles, "platform": bool(platform and platform.is_active),
            "display_account": f"Resident account {user.pk}" if is_resident else user.get_full_name() or safe_account_label(user),
            "organisation": member.team_record.name if member and member.team_record_id else "Unassigned",
            "history_count": history.get(user.pk, 0), "review_evidence": "Unknown"})
    page.object_list = rows
    return render(request, "platformadmin/access_review.html", {"page_obj": page, "role_filter": role,
        "status_filter": status, "review_evidence": "Unknown until a controlled review is recorded."})


@require_http_methods(["GET", "POST"])
@_require_platform
@never_cache
def recovery(request):
    form = RecoveryEvidenceForm(request.POST if request.method == "POST" and request.POST.get("action") == "record" else None)
    review_form = EvidenceReviewForm(request.POST if request.method == "POST" and request.POST.get("action") == "review" else None)
    if request.method == "POST" and request.POST.get("action") == "record":
        if form.is_valid():
            with transaction.atomic():
                evidence = form.save(commit=False)
                evidence.operator = request.user
                evidence.save()
                record_platform_audit(actor=request.user, category="recovery", action="recovery_evidence_recorded",
                    outcome="success", resource_type="recovery_evidence",
                    summary="Operator-recorded backup or restore evidence saved; verification remains separate.")
            messages.success(request, "Recovery evidence recorded. It is not verified until another administrator reviews it.")
            return redirect("platformadmin:recovery")
    elif request.method == "POST" and request.POST.get("action") == "review":
        if review_form.is_valid():
            evidence = get_object_or_404(PlatformRecoveryEvidence, pk=review_form.cleaned_data["evidence_id"])
            if evidence.operator_id == request.user.pk:
                review_form.add_error(None, "A second administrator must review recovery evidence.")
            else:
                evidence.result = review_form.cleaned_data["decision"]
                evidence.evidence_reference = review_form.cleaned_data["evidence_reference"]
                evidence.reviewer = request.user
                evidence.reviewed_at = timezone.now()
                evidence.save(update_fields=["result", "evidence_reference", "reviewer", "reviewed_at"])
                record_platform_audit(actor=request.user, category="recovery", action="recovery_evidence_reviewed",
                    outcome="success", resource_type="recovery_evidence",
                    summary="Recovery evidence received an independent reviewer decision.")
                messages.success(request, "Recovery evidence review recorded.")
                return redirect("platformadmin:recovery")
    verified = PlatformRecoveryEvidence.objects.filter(result="passed", reviewer__isnull=False,
        reviewed_at__isnull=False).exclude(evidence_reference="").exclude(operator_id=models_f("reviewer_id"))
    database_backup = verified.filter(activity="backup", scope__in=["database", "database_media"]).first()
    media_backup = verified.filter(activity="backup", scope__in=["media", "database_media"]).first()
    database_restore = verified.filter(activity="restore_test", scope__in=["database", "database_media"]).first()
    media_restore = verified.filter(activity="restore_test", scope__in=["media", "database_media"]).first()
    recovery_verified = all((database_backup, media_backup, database_restore, media_restore))
    records = PlatformRecoveryEvidence.objects.select_related("operator", "reviewer")[:100]
    return render(request, "platformadmin/recovery.html", {"form": form, "review_form": review_form,
        "records": records, "database_backup": database_backup, "media_backup": media_backup,
        "database_restore": database_restore, "media_restore": media_restore,
        "recovery_verified": recovery_verified,
        "readiness": "Verified" if recovery_verified else "No verified recovery path",
        "checked_at": timezone.now()}, status=400 if request.method == "POST" else 200)


@require_http_methods(["GET", "POST"])
@_require_platform
@never_cache
def data_governance(request):
    active_action = request.POST.get("action", "") if request.method == "POST" else ""
    retention_instance = PlatformRetentionRule.objects.filter(category=request.POST.get("category", "")).first() if active_action == "retention" else None
    category_instance = PlatformDataCategory.objects.filter(code=request.POST.get("code", "")).first() if active_action == "category" else None
    retention_form = RetentionRuleForm(request.POST if active_action == "retention" else None, instance=retention_instance)
    category_form = DataCategoryForm(request.POST if active_action == "category" else None, instance=category_instance)
    request_form = DataSubjectRequestForm(request.POST if active_action == "subject_request" else None)
    request_update_form = DataSubjectRequestUpdateForm(request.POST if active_action == "subject_request_update" else None)
    assessment_form = PrivacyAssessmentForm(request.POST if active_action == "assessment" else None)
    candidate_form = DispositionCandidateForm(request.POST if active_action == "disposition_candidate" else None)
    hold_form = PreservationHoldForm(request.POST if active_action == "preservation_hold" else None)
    release_form = ReleasePreservationHoldForm(request.POST if active_action == "release_hold" else None)
    actions = {
        "retention": (retention_form, "privacy", "retention_rule_saved", "retention_rule", "Retention schedule entry"),
        "category": (category_form, "privacy", "data_category_saved", "data_category", "Personal-data category register entry"),
        "subject_request": (request_form, "privacy", "data_subject_request_recorded", "data_subject_request", "Data-subject request tracking entry"),
        "subject_request_update": (request_update_form, "privacy", "data_subject_request_updated", "data_subject_request", "Data-subject request status update"),
        "assessment": (assessment_form, "privacy", "privacy_assessment_recorded", "privacy_assessment", "Privacy assessment record"),
        "disposition_candidate": (candidate_form, "privacy", "disposition_candidate_recorded", "disposition_candidate", "Retention eligibility record"),
        "preservation_hold": (hold_form, "privacy", "preservation_hold_recorded", "preservation_hold", "Preservation hold"),
        "release_hold": (release_form, "privacy", "preservation_hold_released", "preservation_hold", "Preservation hold release"),
    }
    if active_action in actions:
        form, audit_category, audit_action, resource, summary = actions[active_action]
        if form.is_valid():
            no_op = False
            with transaction.atomic():
                if active_action == "retention":
                    item = form.save(commit=False)
                    full_approval = bool(item.duration_days is not None and item.authority
                        and item.effective_date and item.approval_reference)
                    item.approved_by = request.user if full_approval else None
                    item.save()
                elif active_action == "category":
                    item = form.save(commit=False)
                    item.reviewed_by = request.user if item.status == "approved" else None
                    item.save()
                elif active_action == "subject_request":
                    item = form.save(commit=False)
                    item.status = "received"
                    item.reviewer = request.user
                    item.save()
                elif active_action == "subject_request_update":
                    item = get_object_or_404(PlatformDataSubjectRequest.objects.select_for_update(),
                        pk=form.cleaned_data["request_id"])
                    next_status = form.cleaned_data["status"]
                    if next_status == item.status:
                        no_op = True
                        item = None
                    elif next_status not in REQUEST_TRANSITIONS[item.status]:
                        form.add_error("status", "This request is in a final state and cannot be changed through this workflow.")
                        item = None
                    else:
                        item.status = next_status
                        item.reviewer = request.user
                        item.processed_at = timezone.now() if next_status in {"completed", "declined"} else None
                        item.save(update_fields=["status", "reviewer", "processed_at"])
                elif active_action == "disposition_candidate":
                    item = form.save(commit=False)
                    item.registered_by = request.user
                    item.save()
                elif active_action == "preservation_hold":
                    candidate = get_object_or_404(PlatformDispositionCandidate.objects.select_for_update(),
                        pk=form.cleaned_data["candidate_id"])
                    item = PlatformPreservationHold.objects.create(candidate=candidate,
                        reason=form.cleaned_data["reason"],
                        authority_reference=form.cleaned_data["authority_reference"],
                        evidence_reference=form.cleaned_data["evidence_reference"],
                        recorded_by=request.user)
                elif active_action == "release_hold":
                    item = get_object_or_404(PlatformPreservationHold.objects.select_for_update(),
                        pk=form.cleaned_data["hold_id"])
                    if item.released_at:
                        form.add_error(None, "This preservation hold has already been released.")
                    elif item.recorded_by_id == request.user.pk:
                        form.add_error(None, "A different administrator must review the hold release.")
                    else:
                        item.released_by = request.user
                        item.released_at = timezone.now()
                        item.release_reference = form.cleaned_data["release_reference"]
                        item.save(update_fields=["released_by", "released_at", "release_reference"])
                    if form.errors:
                        transaction.set_rollback(True)
                        item = None
                else:
                    item = form.save(commit=False)
                    item.reviewer = request.user
                    item.reviewed_at = timezone.now()
                    item.save()
                if item is not None:
                    record_platform_audit(actor=request.user, category=audit_category, action=audit_action,
                        outcome="success", resource_type=resource, resource_ref=str(item.pk),
                        summary=summary + " recorded without underlying personal data.")
            if not form.errors:
                messages.success(request, "No status change was required." if no_op else summary + " recorded.")
                return redirect("platformadmin:data_governance")
    if active_action not in actions and request.method == "POST":
        active_action = "invalid"
    retention_rules = list(PlatformRetentionRule.objects.select_related("approved_by").order_by("category"))
    candidates = list(PlatformDispositionCandidate.objects.select_related("retention_rule")
        .prefetch_related("preservation_holds").order_by("record_created_at", "pk")[:100])
    today = timezone.localdate()
    for candidate in candidates:
        rule = candidate.retention_rule
        candidate.expiry_date = None
        candidate.eligibility = "Unknown · retention schedule is not approved"
        candidate.has_active_hold = any(hold.active for hold in candidate.preservation_holds.all())
        if rule.is_approved:
            candidate.expiry_date = candidate.record_created_at + timedelta(days=rule.duration_days)
            if rule.effective_date > today:
                candidate.eligibility = "Not yet effective"
            elif candidate.record_created_at < rule.effective_date:
                candidate.eligibility = "Unknown · applicability to earlier records is not established"
            elif candidate.expiry_date > today:
                candidate.eligibility = "Retain until " + candidate.expiry_date.isoformat()
            elif candidate.has_active_hold:
                candidate.eligibility = "Preservation hold"
            else:
                candidate.eligibility = "Eligible for authorised disposition"
    holds = PlatformPreservationHold.objects.select_related("candidate", "recorded_by", "released_by")[:100]
    if not candidate_form.is_bound:
        candidate_form.fields["retention_rule"].queryset = PlatformRetentionRule.objects.order_by("category")
    return render(request, "platformadmin/data_governance.html", {
        "retention_form": retention_form, "category_form": category_form,
        "request_form": request_form, "request_update_form": request_update_form,
        "assessment_form": assessment_form, "candidate_form": candidate_form,
        "hold_form": hold_form, "release_form": release_form,
        "retention_rules": retention_rules, "candidates": candidates, "holds": holds,
        "data_categories": PlatformDataCategory.objects.select_related("reviewed_by").order_by("code"),
        "subject_requests": PlatformDataSubjectRequest.objects.select_related("reviewer")[:50],
        "assessments": PlatformPrivacyAssessment.objects.select_related("reviewer")[:50],
    }, status=400 if request.method == "POST" else 200)


@require_http_methods(["GET", "POST"])
@_require_platform
@never_cache
def requirements(request):
    catalog_path = Path(__file__).parent / "data" / "requirements.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8-sig"))
    active_action = request.POST.get("action", "") if request.method == "POST" else ""
    form = EvidenceRecordForm(request.POST if active_action == "record_evidence" else None)
    review_form = EvidenceReviewForm(request.POST if active_action == "review_evidence" else None)
    requirement_ids = {row["id"] for row in catalog}
    if request.method == "POST" and active_action == "record_evidence":
        if form.is_valid():
            item = form.save(commit=False)
            item.recorded_by = request.user
            allowed = requirement_ids if item.record_type == "requirement" else {code for code, _label in RELEASE_CHECKS}
            if item.record_code not in allowed:
                form.add_error("record_code", "Choose an identifier in the published catalogue.")
            else:
                item.save()
                record_platform_audit(actor=request.user, category="release", action="evidence_recorded",
                    outcome="success", resource_type=item.record_type,
                    summary="Requirement or release evidence was recorded for independent review.")
                return redirect("platformadmin:requirements")
    elif request.method == "POST" and active_action == "review_evidence":
        if review_form.is_valid():
            item = get_object_or_404(PlatformEvidenceRecord, pk=review_form.cleaned_data["evidence_id"])
            if item.recorded_by_id == request.user.pk:
                review_form.add_error(None, "Evidence must be reviewed by another authorised administrator.")
            else:
                item.result = review_form.cleaned_data["decision"]
                item.evidence_reference = review_form.cleaned_data["evidence_reference"]
                item.reviewed_by = request.user
                item.reviewed_at = timezone.now()
                item.save(update_fields=["result", "evidence_reference", "reviewed_by", "reviewed_at"])
                record_platform_audit(actor=request.user, category="release", action="evidence_reviewed",
                    outcome="success", resource_type=item.record_type, summary="Evidence received a separate administrator review.")
                return redirect("platformadmin:requirements")
    invalid_post = request.method == "POST" and (
        active_action not in {"record_evidence", "review_evidence"}
        or bool(form.errors) or bool(review_form.errors))
    codes = [row["id"] for row in catalog]
    latest = {}
    for item in PlatformEvidenceRecord.objects.filter(record_type="requirement", record_code__in=codes).select_related("recorded_by", "reviewed_by"):
        latest.setdefault(item.record_code, item)
    query = request.GET.get("q", "").strip()[:100].casefold()
    priority = request.GET.get("priority", "all")
    rows = []
    for item in catalog:
        evidence = latest.get(item["id"])
        status = "Unverified" if not evidence else ("Passed" if evidence.supported_pass else evidence.result.replace("_", " ").title())
        item = {**item, "evidence": evidence, "evidence_status": status}
        if priority in {"must", "should"} and item["priority"].lower() != priority:
            continue
        if query and query not in (item["id"] + " " + item["description"]).casefold():
            continue
        rows.append(item)
    if priority not in {"must", "should"}:
        priority = "all"
    release_rows = []
    release_latest = {}
    for item in PlatformEvidenceRecord.objects.filter(record_type="release_check").select_related("recorded_by", "reviewed_by"):
        release_latest.setdefault(item.record_code, item)
    for code, label in RELEASE_CHECKS:
        evidence = release_latest.get(code)
        release_rows.append({"code": code, "label": label, "evidence": evidence,
            "evidence_status": "Unverified" if not evidence else "Passed" if evidence.supported_pass else evidence.result.title()})
    form.fields["record_code"].widget = forms.Select(choices=[("", "Choose an ID"),
        *((row["id"], row["id"]) for row in catalog), *((code, code) for code, _label in RELEASE_CHECKS)])
    return render(request, "platformadmin/compliance.html", {"rows": rows, "page_obj": Paginator(rows, 20).get_page(request.GET.get("page")),
        "query": query, "priority_filter": priority, "form": form, "review_form": review_form,
        "release_checks": release_rows, "must_count": sum(row["priority"].lower() == "must" for row in catalog),
        "requirement_count": len(catalog)}, status=400 if invalid_post else 200)


def models_f(field_name):
    from django.db.models import F
    return F(field_name)
