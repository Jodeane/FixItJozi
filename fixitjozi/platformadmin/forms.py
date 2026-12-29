from django import forms
from django.core.exceptions import ValidationError
import re

from core.models import (PlatformDataCategory, PlatformDataSubjectRequest, PlatformEvidenceRecord,
    PlatformDispositionCandidate, PlatformIncident, PlatformPreservationHold, PlatformPrivacyAssessment,
    PlatformRecoveryEvidence, PlatformRetentionRule, PlatformSecurityReview)


def _reference(value, label="Reference"):
    value = (value or "").strip()
    if value and (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/#:-]{0,199}", value)
            or re.search(r"(?i)(?:https?|ftp)://|www\.", value)):
        raise ValidationError(f"{label} must be an opaque evidence identifier without a URL, personal data, or secret.")
    digits = re.sub(r"\D", "", value)
    if re.fullmatch(r"[+0-9(). -]+", value) and 8 <= len(digits) <= 15:
        raise ValidationError(f"{label} must not be a phone number.")
    return value


class RecoveryEvidenceForm(forms.ModelForm):
    declared_result = forms.ChoiceField(choices=[("recorded", "Recorded"), ("unverified", "Unverified"), ("failed", "Failed")])

    class Meta:
        model = PlatformRecoveryEvidence
        fields = ["activity", "scope", "declared_result", "evidence_reference"]
        widgets = {"evidence_reference": forms.TextInput(attrs={"maxlength": 160,
            "placeholder": "Reference in an approved evidence store"})}

    def save(self, commit=True):
        item = super().save(commit=False)
        item.result = self.cleaned_data["declared_result"]
        if commit:
            item.save()
        return item

    def clean_evidence_reference(self):
        return _reference(self.cleaned_data.get("evidence_reference"))

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("declared_result") == "failed" and not cleaned.get("evidence_reference"):
            raise ValidationError("A failed backup or restore test requires an evidence reference.")
        return cleaned


class RetentionRuleForm(forms.ModelForm):
    duration_days = forms.IntegerField(required=False, min_value=1)

    class Meta:
        model = PlatformRetentionRule
        fields = ["category", "duration_days", "authority", "effective_date", "approval_reference"]

    def clean_category(self):
        return self.cleaned_data["category"].strip().lower()

    def clean_approval_reference(self):
        return _reference(self.cleaned_data.get("approval_reference"), "Approval reference")


class DispositionCandidateForm(forms.ModelForm):
    class Meta:
        model = PlatformDispositionCandidate
        fields = ["retention_rule", "evidence_reference", "record_created_at"]
        widgets = {"record_created_at": forms.DateInput(attrs={"type": "date"}),
            "evidence_reference": forms.TextInput(attrs={"maxlength": 160,
                "placeholder": "Opaque reference in the governed record system"})}

    def clean_evidence_reference(self):
        value = _reference(self.cleaned_data.get("evidence_reference"))
        if not value:
            raise ValidationError("Provide an opaque record reference.")
        return value


class PreservationHoldForm(forms.Form):
    candidate_id = forms.IntegerField(widget=forms.HiddenInput)
    reason = forms.ChoiceField(choices=PlatformPreservationHold.REASONS)
    authority_reference = forms.CharField(max_length=160)
    evidence_reference = forms.CharField(max_length=160)

    def clean_authority_reference(self):
        value = _reference(self.cleaned_data["authority_reference"], "Authority reference")
        if not value:
            raise ValidationError("Provide an authority reference for the hold.")
        return value

    def clean_evidence_reference(self):
        value = _reference(self.cleaned_data["evidence_reference"])
        if not value:
            raise ValidationError("Provide an evidence reference for the hold.")
        return value


class ReleasePreservationHoldForm(forms.Form):
    hold_id = forms.IntegerField(widget=forms.HiddenInput)
    release_reference = forms.CharField(max_length=160)

    def clean_release_reference(self):
        value = _reference(self.cleaned_data["release_reference"], "Release reference")
        if not value:
            raise ValidationError("Provide an authority or evidence reference to release this hold.")
        return value


class DataCategoryForm(forms.ModelForm):
    class Meta:
        model = PlatformDataCategory
        fields = ["code", "data_categories", "purpose", "responsible_function", "safeguards",
            "status", "authority", "approval_reference"]

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("status") == "approved" and not (cleaned.get("authority") and cleaned.get("approval_reference")):
            raise ValidationError("An approved register entry requires its authority and approval reference.")
        return cleaned


class DataSubjectRequestForm(forms.ModelForm):
    class Meta:
        model = PlatformDataSubjectRequest
        fields = ["request_category", "responsible_function"]


class DataSubjectRequestUpdateForm(forms.Form):
    request_id = forms.IntegerField(widget=forms.HiddenInput)
    status = forms.ChoiceField(choices=PlatformDataSubjectRequest.STATUSES)


class PrivacyAssessmentForm(forms.ModelForm):
    event_category = forms.ChoiceField(choices=[("security_review", "Security review"),
        ("privacy_review", "Privacy review"), ("incident_assessment", "Incident assessment"),
        ("other_governance", "Other governance review")])
    class Meta:
        model = PlatformPrivacyAssessment
        fields = ["event_category", "classification", "notification_state", "evidence_reference"]

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("notification_state") == "notified" and not cleaned.get("evidence_reference"):
            raise ValidationError("A recorded notification requires a reference to its evidence.")
        return cleaned

    def clean_evidence_reference(self):
        return _reference(self.cleaned_data.get("evidence_reference"))


class EvidenceRecordForm(forms.ModelForm):
    class Meta:
        model = PlatformEvidenceRecord
        fields = ["record_type", "record_code", "result", "verification_method", "evidence_reference"]

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("result") == "passed":
            raise ValidationError("Passing evidence requires a separate review by another authorised administrator.")
        if cleaned.get("result") == "failed" and not cleaned.get("evidence_reference"):
            raise ValidationError("A failed result requires an evidence reference.")
        return cleaned

    def clean_evidence_reference(self):
        return _reference(self.cleaned_data.get("evidence_reference"))


class EvidenceReviewForm(forms.Form):
    evidence_id = forms.IntegerField(widget=forms.HiddenInput)
    decision = forms.ChoiceField(choices=[("passed", "Pass after review"), ("failed", "Mark failed")])
    evidence_reference = forms.CharField(max_length=200)

    def clean_evidence_reference(self):
        value = _reference(self.cleaned_data["evidence_reference"])
        if not value:
            raise ValidationError("Provide a reference to the evidence reviewed.")
        return value


class SecurityReviewForm(forms.ModelForm):
    event_category = forms.ChoiceField(choices=[("failed_staff_sign_in", "Failed staff sign-in"),
        ("resident_otp", "Resident OTP challenge"), ("login_throttled", "Staff login throttle"),
        ("otp_throttled", "OTP request throttle"), ("otp_delivery_unavailable", "OTP delivery unavailable"),
        ("otp_verification_rejected", "OTP verification rejected")])

    class Meta:
        model = PlatformSecurityReview
        fields = ["event_category", "decision"]


class PlatformIncidentForm(forms.ModelForm):
    confirm_classification = forms.BooleanField(required=False)

    class Meta:
        model = PlatformIncident
        fields = ["category", "classification", "severity", "status", "evidence_reference"]

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("classification") == "confirmed" and not cleaned.get("confirm_classification"):
            raise ValidationError("Confirm the evidence-based incident classification before saving.")
        if not cleaned.get("evidence_reference"):
            raise ValidationError("Add an opaque reference to the supporting incident evidence.")
        return cleaned

    def clean_evidence_reference(self):
        return _reference(self.cleaned_data.get("evidence_reference"), "Evidence reference")
