import secrets
import uuid

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _
from .config import NEIGHBOURHOODS


def report_reference():
    return "JHB" + secrets.token_hex(6).upper()


class UserProfile(models.Model):
    auth_user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="resident_profile", null=True, blank=True)
    phone = models.CharField(max_length=15, unique=True)
    email = models.EmailField(blank=True, null=True)
    neighbourhood = models.CharField(max_length=80, choices=NEIGHBOURHOODS, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.phone


class Report(models.Model):
    NEIGHBOURHOODS = NEIGHBOURHOODS
    TEAMS = [("roads", _("Roads & traffic team")), ("water", _("Water & sanitation team")),
        ("electricity", _("Electricity team")), ("waste", _("Waste & refuse team")),
        ("parks", _("Parks team")), ("transport", _("Transport team")), ("general", _("General services team"))]
    ISSUE_TYPES = [("electricity", _("Electricity")), ("gas", _("Gas")), ("parks", _("Parks")),
        ("roads", _("Roads")), ("traffic", _("Traffic lights")), ("transport", _("Transport")),
        ("waste", _("Waste & refuse")), ("water", _("Water & sanitation"))]
    ASSESSED_PRIORITIES = [("low", _("Low")), ("medium", _("Medium")), ("high", _("High"))]
    PRIORITY_CHOICES = [("unreviewed", "Awaiting assessment"), *ASSESSED_PRIORITIES]
    STATUS_CHOICES = [("logged", _("Logged")), ("assigned", _("Assigned")),
        ("in_progress", _("In progress")), ("resolved", _("Resolved"))]
    issue_type = models.CharField(max_length=50, choices=ISSUE_TYPES)
    subcategory = models.CharField(max_length=100, blank=True)
    title = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    address = models.CharField(max_length=255, blank=True)
    neighbourhood = models.CharField(max_length=80, choices=NEIGHBOURHOODS, blank=True, db_index=True)
    photo = models.ImageField(upload_to="reports/photos/%Y/%m/", null=True, blank=True)
    voice_note = models.FileField(upload_to="reports/audio/%Y/%m/", null=True, blank=True)
    voice_transcript = models.TextField(blank=True, max_length=5000)
    location_accuracy = models.CharField(max_length=16, default="pin", choices=[("pin", "Selected location"), ("area", "Approximate neighbourhood")])
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default="unreviewed")
    priority_assessed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="priority_assessments")
    priority_assessed_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="logged", db_index=True)
    reference_number = models.CharField(max_length=40, unique=True, default=report_reference, editable=False)
    user = models.ForeignKey(UserProfile, on_delete=models.SET_NULL, related_name="reports", null=True, blank=True)
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="assigned_reports")
    assigned_team = models.CharField(max_length=25, choices=TEAMS, blank=True)
    department = models.ForeignKey("ServiceDepartment", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="reports")
    submission_key = models.UUIDField(null=True, blank=True, unique=True, editable=False)
    resolution_version = models.PositiveIntegerField(default=0)
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    asset = models.ForeignKey("RegisteredAsset", on_delete=models.SET_NULL, related_name="reports",
        null=True, blank=True, editable=False)
    asset_label = models.CharField(max_length=200, blank=True, editable=False)

    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [models.CheckConstraint(condition=models.Q(priority__in=["unreviewed", "low", "medium", "high"]), name="valid_report_priority")]

    def __str__(self):
        return f"{self.reference_number} - {self.title}"

    @property
    def photo_manifest(self):
        return [{key: value for key, value in picture.items() if key != "file"} for picture in self.evidence_photos]

    @property
    def evidence_photos(self):
        photos = [{"key": "primary", "url": self.photo.url, "name": "Photo 1", "file": self.photo}] if self.photo else []
        start = len(photos) + 1
        photos.extend({"key": str(photo.pk), "url": photo.image.url, "name": f"Photo {index}", "file": photo.image}
            for index, photo in enumerate(self.additional_photos.all(), start))
        return photos


class ReportPhoto(models.Model):
    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name="additional_photos")
    image = models.ImageField(upload_to="reports/photos/%Y/%m/")

    class Meta:
        ordering = ["pk"]


class TeamMember(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="team_member")
    role = models.CharField(max_length=12, choices=[("admin", "COJ Administrator"), ("worker", "Worker")])
    team = models.CharField(max_length=25, choices=Report.TEAMS, blank=True)
    team_record = models.ForeignKey("Team", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="members")
    department = models.ForeignKey("ServiceDepartment", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="team_members")
    must_change_password = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.user.get_username()} · {self.get_role_display()}"


class TeamAudit(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="team_actions")
    subject = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="team_changes")
    action = models.CharField(max_length=30)
    summary = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]


class TeamLoginAttempt(models.Model):
    identity_hash = models.CharField(max_length=64, db_index=True)
    ip_hash = models.CharField(max_length=64, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)


class JWTSession(models.Model):
    """Server revocation for a signed access/refresh token pair; no token text stored."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class OTP(models.Model):
    VERIFICATION_STATES = [("pending", "Pending"), ("verified", "Code verified"),
        ("invalidated", "Invalidated"), ("unknown", "Unknown (legacy outcome)")]
    phone = models.CharField(max_length=15, db_index=True)
    code = models.CharField(max_length=128)
    session_key = models.CharField(max_length=40, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    request_ip_hash = models.CharField(max_length=64, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_verified = models.BooleanField(default=False)
    verification_status = models.CharField(max_length=12, choices=VERIFICATION_STATES, default="pending", db_index=True)
    delivery_status = models.CharField(max_length=12, choices=[("unknown", "Unknown"), ("failed", "Failed")], default="unknown")

    def __str__(self):
        return f"OTP request #{self.pk}"


class ReportUpdate(models.Model):
    STATUS_CHOICES = Report.STATUS_CHOICES
    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name="updates")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    note = models.TextField(blank=True)
    kind = models.CharField(max_length=20, default="status", choices=[("status", "Status update"),
        ("repair", "Repair evidence"), ("confirmation", "Resident confirmation"), ("reopened", "Reopened"), ("edit", "Resident correction"), ("priority", "Priority assessment")])
    priority = models.CharField(max_length=10, choices=Report.PRIORITY_CHOICES, blank=True)
    photo = models.ImageField(upload_to="reports/repairs/%Y/%m/", null=True, blank=True)
    resolution_version = models.PositiveIntegerField(default=0)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "pk"]

    def __str__(self):
        return f"{self.report.reference_number} - {self.status}"


class ResolutionFeedback(models.Model):
    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name="feedback")
    user = models.ForeignKey(UserProfile, on_delete=models.CASCADE)
    is_resolved = models.BooleanField()
    resolution_version = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["report", "user"], name="unique_resolution_feedback")]


class Vote(models.Model):
    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name="votes")
    user = models.ForeignKey(UserProfile, on_delete=models.CASCADE, related_name="votes")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["report", "user"], name="unique_report_vote")]


class CommunityVerification(models.Model):
    """A neighbour's latest observation for a particular repair attempt."""
    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name="community_verifications")
    user = models.ForeignKey(UserProfile, on_delete=models.CASCADE, related_name="community_verifications")
    resolution_version = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    observed_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["report", "user", "resolution_version"], name="unique_community_observation")]


class RegisteredAsset(models.Model):
    TYPES = [("streetlight", "Streetlight"), ("bin", "Bin"), ("facility", "Facility")]
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    code = models.SlugField(max_length=40, unique=True)
    name = models.CharField(max_length=120)
    asset_type = models.CharField(max_length=16, choices=TYPES)
    category = models.CharField(max_length=50, choices=Report.ISSUE_TYPES)
    address = models.CharField(max_length=255)
    neighbourhood = models.CharField(max_length=80, choices=NEIGHBOURHOODS)
    latitude = models.FloatField()
    longitude = models.FloatField()
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, editable=False, related_name="registered_assets")
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, editable=False, related_name="updated_assets")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["code"]
        constraints = [models.CheckConstraint(condition=models.Q(latitude__gte=-90, latitude__lte=90,
            longitude__gte=-180, longitude__lte=180), name="valid_asset_coordinates")]

    def __str__(self):
        return f"{self.code} · {self.name}"


class ServiceGate(models.Model):
    """A shared reservation prevents external-service bursts across worker processes."""
    name = models.CharField(max_length=40, primary_key=True)
    next_allowed_at = models.DateTimeField()


class ReportEditReceipt(models.Model):
    """Acknowledgement for an owner's retried edit; stores no draft contents."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name="edit_receipts")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="report_edit_receipts")
    created_at = models.DateTimeField(auto_now_add=True)


class PlatformAdministrator(models.Model):
    """Explicit technical-platform access; never inferred from Django staff flags."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="platform_administrator")
    is_active = models.BooleanField(default=True, db_index=True)
    granted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="platform_grants_made")
    granted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "System Administrator membership"
        verbose_name_plural = "System Administrator memberships"

    def __str__(self):
        return f"System Administrator: {self.user.get_username()}"


class PlatformAdministratorAudit(models.Model):
    ACTIONS = [("granted", "Granted"), ("revoked", "Revoked")]
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="platform_administrator_actions")
    subject = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="platform_administrator_changes")
    action = models.CharField(max_length=12, choices=ACTIONS)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "System Administrator access audit"
        verbose_name_plural = "System Administrator access audits"
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return f"{self.action} platform access"


class PlatformRequestMetric(models.Model):
    """Privacy-safe HTTP sample. Never stores the request path or query string."""
    route_id = models.CharField(max_length=100, db_index=True)
    method = models.CharField(max_length=8)
    status_code = models.PositiveSmallIntegerField()
    duration_ms = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        indexes = [models.Index(fields=["created_at", "route_id"], name="plt_metric_time_route")]


class PlatformErrorEvent(models.Model):
    """An occurrence marker; deliberately excludes messages and stack traces."""
    route_id = models.CharField(max_length=100, db_index=True)
    exception_type = models.CharField(max_length=80)
    status_code = models.PositiveSmallIntegerField(default=500)
    fingerprint = models.CharField(max_length=64, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        indexes = [models.Index(fields=["created_at", "route_id"], name="plt_error_time_route")]


class PlatformAuditEvent(models.Model):
    """Append-oriented, allowlisted record for privileged governance actions."""
    CATEGORIES = [(value, value.replace("_", " ").title()) for value in (
        "account", "organisation", "security", "audit", "recovery", "privacy", "configuration", "release")]
    OUTCOMES = [(value, value.title()) for value in ("success", "rejected", "failure")]
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="platform_audit_actions")
    subject = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="platform_audit_changes")
    category = models.CharField(max_length=20, choices=CATEGORIES, db_index=True)
    action = models.CharField(max_length=40, db_index=True)
    outcome = models.CharField(max_length=12, choices=OUTCOMES, db_index=True)
    resource_type = models.CharField(max_length=40)
    resource_ref = models.CharField(max_length=80, blank=True)
    summary = models.CharField(max_length=240)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        indexes = [models.Index(fields=["created_at", "category", "outcome"], name="plt_audit_time_cat_out")]


class PlatformSecurityEvent(models.Model):
    CATEGORIES = [(value, value.replace("_", " ").title()) for value in (
        "login_throttled", "authentication_rejected", "otp_throttled", "otp_verification_rejected",
        "otp_delivery_unavailable")]
    OUTCOMES = [(value, value.replace("_", " ").title()) for value in (
        "rejected", "unavailable")]
    category = models.CharField(max_length=32, choices=CATEGORIES, db_index=True)
    outcome = models.CharField(max_length=16, choices=OUTCOMES)
    route_id = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        indexes = [models.Index(fields=["created_at", "category"], name="plt_sec_time_cat")]


class PlatformSecurityReview(models.Model):
    DECISIONS = [(value, value.replace("_", " ").title()) for value in (
        "monitor", "benign", "escalated", "not_established")]
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, related_name="platform_security_reviews")
    event_category = models.CharField(max_length=32)
    decision = models.CharField(max_length=20, choices=DECISIONS)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-pk"]


class PlatformIncident(models.Model):
    CATEGORIES = [(value, value.replace("_", " ").title()) for value in (
        "authentication", "service_availability", "privacy", "data_integrity", "other_security")]
    CLASSIFICATIONS = [(value, value.replace("_", " ").title()) for value in (
        "suspected", "confirmed", "not_established")]
    SEVERITIES = [(value, value.title()) for value in ("low", "medium", "high", "critical")]
    STATES = [(value, value.replace("_", " ").title()) for value in (
        "open", "investigating", "contained", "resolved", "closed")]
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    category = models.CharField(max_length=32, choices=CATEGORIES, db_index=True)
    classification = models.CharField(max_length=20, choices=CLASSIFICATIONS, default="suspected", db_index=True)
    severity = models.CharField(max_length=12, choices=SEVERITIES, default="medium")
    status = models.CharField(max_length=16, choices=STATES, default="open", db_index=True)
    evidence_reference = models.CharField(max_length=160, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, related_name="platform_incidents_created")
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, related_name="platform_incidents_updated")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-updated_at", "-pk"]


class PlatformRecoveryEvidence(models.Model):
    SCOPES = [(value, value.title()) for value in ("database", "media", "database_media")]
    ACTIVITIES = [("backup", "Backup"), ("restore_test", "Restore test")]
    RESULTS = [(value, value.replace("_", " ").title()) for value in (
        "recorded", "passed", "failed", "unverified")]
    activity = models.CharField(max_length=16, choices=ACTIVITIES)
    scope = models.CharField(max_length=16, choices=SCOPES)
    result = models.CharField(max_length=16, choices=RESULTS, default="unverified")
    operator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, related_name="platform_recovery_entries")
    evidence_reference = models.CharField(max_length=160, blank=True)
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="platform_recovery_reviews")
    recorded_at = models.DateTimeField(auto_now_add=True, db_index=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-recorded_at", "-pk"]

    @property
    def verified(self):
        return bool(self.result == "passed" and self.evidence_reference and self.reviewer_id and self.reviewed_at)


class PlatformRetentionRule(models.Model):
    category = models.SlugField(max_length=60, unique=True)
    duration_days = models.PositiveIntegerField(null=True, blank=True)
    authority = models.CharField(max_length=160, blank=True)
    effective_date = models.DateField(null=True, blank=True)
    approval_reference = models.CharField(max_length=160, blank=True)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="approved_retention_rules")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=(models.Q(duration_days__isnull=True)
            | models.Q(duration_days__gt=0)), name="positive_retention_duration")]

    @property
    def is_approved(self):
        return bool(self.duration_days is not None and self.authority and self.effective_date
            and self.approval_reference and self.approved_by_id)


class PlatformDispositionCandidate(models.Model):
    """Privacy-safe inventory reference used only to evaluate authorised retention."""
    retention_rule = models.ForeignKey(PlatformRetentionRule, on_delete=models.PROTECT,
        related_name="disposition_candidates")
    evidence_reference = models.CharField(max_length=160)
    record_created_at = models.DateField()
    registered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, related_name="platform_disposition_candidates")
    registered_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["record_created_at", "pk"]


class PlatformPreservationHold(models.Model):
    REASONS = [(value, value.replace("_", " ").title()) for value in (
        "legal_hold", "investigation", "contractual", "operational", "other")]
    candidate = models.ForeignKey(PlatformDispositionCandidate, on_delete=models.CASCADE,
        related_name="preservation_holds")
    reason = models.CharField(max_length=20, choices=REASONS)
    authority_reference = models.CharField(max_length=160)
    evidence_reference = models.CharField(max_length=160)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, related_name="platform_preservation_holds_recorded")
    recorded_at = models.DateTimeField(auto_now_add=True, db_index=True)
    released_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="platform_preservation_holds_released")
    released_at = models.DateTimeField(null=True, blank=True)
    release_reference = models.CharField(max_length=160, blank=True)

    class Meta:
        ordering = ["-recorded_at", "-pk"]

    @property
    def active(self):
        return self.released_at is None


class PlatformDataCategory(models.Model):
    STATUS = [(value, value.replace("_", " ").title()) for value in ("draft", "documented", "approved")]
    code = models.SlugField(max_length=60, unique=True)
    data_categories = models.CharField(max_length=240)
    purpose = models.CharField(max_length=240)
    responsible_function = models.CharField(max_length=120)
    safeguards = models.CharField(max_length=240)
    status = models.CharField(max_length=12, choices=STATUS, default="draft")
    authority = models.CharField(max_length=160, blank=True)
    approval_reference = models.CharField(max_length=160, blank=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="reviewed_data_categories")
    updated_at = models.DateTimeField(auto_now=True)


class PlatformDataSubjectRequest(models.Model):
    CATEGORIES = [(value, value.replace("_", " ").title()) for value in (
        "access", "correction", "deletion", "objection", "other")]
    STATUSES = [(value, value.replace("_", " ").title()) for value in (
        "received", "in_review", "awaiting_information", "completed", "declined")]
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    request_category = models.CharField(max_length=20, choices=CATEGORIES)
    responsible_function = models.CharField(max_length=120)
    status = models.CharField(max_length=24, choices=STATUSES, default="received")
    received_at = models.DateTimeField(auto_now_add=True, db_index=True)
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="reviewed_data_subject_requests")
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-received_at", "-pk"]


class PlatformPrivacyAssessment(models.Model):
    CLASSIFICATIONS = [(value, value.replace("_", " ").title()) for value in (
        "suspected", "confirmed", "not_established")]
    NOTIFICATION_STATES = [(value, value.replace("_", " ").title()) for value in (
        "unknown", "not_required", "pending", "notified")]
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    event_category = models.CharField(max_length=40)
    classification = models.CharField(max_length=20, choices=CLASSIFICATIONS, default="suspected")
    notification_state = models.CharField(max_length=16, choices=NOTIFICATION_STATES, default="unknown")
    evidence_reference = models.CharField(max_length=160, blank=True)
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="privacy_assessments")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-pk"]


class PlatformEvidenceRecord(models.Model):
    TYPES = [("requirement", "Requirement"), ("release_check", "Release check")]
    RESULTS = [(value, value.replace("_", " ").title()) for value in (
        "unverified", "partial", "passed", "failed", "blocked")]
    record_type = models.CharField(max_length=20, choices=TYPES)
    record_code = models.CharField(max_length=40, db_index=True)
    result = models.CharField(max_length=16, choices=RESULTS, default="unverified")
    verification_method = models.CharField(max_length=80)
    evidence_reference = models.CharField(max_length=200, blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, related_name="platform_evidence_records")
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="reviewed_platform_evidence")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        indexes = [models.Index(fields=["record_type", "record_code", "created_at"], name="plt_evidence_type_code")]

    @property
    def supported_pass(self):
        return self.result == "passed" and bool(self.evidence_reference and self.verification_method
            and self.recorded_by_id and self.reviewed_by_id and self.reviewed_at
            and self.reviewed_by_id != self.recorded_by_id)


class ServiceDepartment(models.Model):
    code = models.SlugField(max_length=40, unique=True)
    name = models.CharField(max_length=100)
    description = models.CharField(max_length=300, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    is_demonstration = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "pk"]

    def __str__(self):
        return self.name


class Team(models.Model):
    code = models.CharField(max_length=25, unique=True)
    name = models.CharField(max_length=100)
    description = models.CharField(max_length=300, blank=True)
    department = models.ForeignKey(ServiceDepartment, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="teams")
    is_active = models.BooleanField(default=True, db_index=True)
    is_demonstration = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "pk"]

    def __str__(self):
        return self.name


class TeamCategory(models.Model):
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="category_links")
    category = models.CharField(max_length=50, choices=Report.ISSUE_TYPES)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["team", "category"], name="unique_team_category")]
        ordering = ["category", "pk"]


class WorkerExpertise(models.Model):
    member = models.ForeignKey(TeamMember, on_delete=models.CASCADE, related_name="expertise_links")
    category = models.CharField(max_length=50, choices=Report.ISSUE_TYPES)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["member", "category"], name="unique_worker_expertise")]
        ordering = ["category", "pk"]


class DepartmentCategory(models.Model):
    department = models.ForeignKey(ServiceDepartment, on_delete=models.CASCADE, related_name="category_links")
    category = models.CharField(max_length=50, choices=Report.ISSUE_TYPES)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["department", "category"], name="unique_department_category")]
        ordering = ["category", "pk"]


class DepartmentAssignmentAudit(models.Model):
    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name="department_assignment_history")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    previous_department = models.ForeignKey(ServiceDepartment, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="previous_assignments")
    department = models.ForeignKey(ServiceDepartment, on_delete=models.SET_NULL, null=True,
        related_name="assignments")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]


class GeographicArea(models.Model):
    AREA_TYPES = [("region", "Region"), ("ward", "Ward"), ("local_area", "Local area / neighbourhood"),
        ("extension", "Extension / sub-area")]
    name = models.CharField(max_length=120)
    area_type = models.CharField(max_length=20, choices=AREA_TYPES, db_index=True)
    parent = models.ForeignKey("self", on_delete=models.SET_NULL, null=True, blank=True, related_name="children")
    boundary_geojson = models.JSONField(null=True, blank=True)
    boundary_source = models.CharField(max_length=200, blank=True)
    boundary_verified = models.BooleanField(default=False)
    is_demonstration = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True, db_index=True)
    intersecting_wards = models.ManyToManyField("self", through="ExtensionWardIntersection",
        through_fields=("extension", "ward"), symmetrical=False, related_name="intersecting_extensions", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["area_type", "name", "parent"], name="unique_geographic_area_parent")]
        ordering = ["area_type", "name", "pk"]

    def __str__(self):
        return self.name


class ExtensionWardIntersection(models.Model):
    extension = models.ForeignKey(GeographicArea, on_delete=models.CASCADE, related_name="ward_intersections")
    ward = models.ForeignKey(GeographicArea, on_delete=models.CASCADE, related_name="extension_intersections")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["extension", "ward"], name="unique_extension_ward_intersection")]

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.extension_id and self.extension.area_type != "extension":
            raise ValidationError({"extension": "The intersecting sub-area must be an extension."})
        if self.ward_id and self.ward.area_type != "ward":
            raise ValidationError({"ward": "The intersecting area must be a ward."})


class ReportAreaClassification(models.Model):
    METHODS = [("coordinate", "Classified from a verified boundary"), ("manual", "Manually classified"),
        ("provisional", "Provisional demonstration classification")]
    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name="area_classifications")
    area = models.ForeignKey(GeographicArea, on_delete=models.PROTECT, related_name="report_classifications")
    method = models.CharField(max_length=16, choices=METHODS)
    classified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    classified_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["report", "area"], name="unique_report_area_classification")]


class InternalFollowUpRule(models.Model):
    category = models.CharField(max_length=50, choices=Report.ISSUE_TYPES, blank=True)
    priority = models.CharField(max_length=10, choices=Report.PRIORITY_CHOICES, blank=True)
    follow_up_days = models.PositiveSmallIntegerField()
    is_active = models.BooleanField(default=True, db_index=True)
    is_demonstration = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["category", "priority"], name="unique_internal_follow_up_rule"),
            models.CheckConstraint(condition=models.Q(follow_up_days__gt=0), name="positive_internal_follow_up_days")]


class ExternalHandoff(models.Model):
    STATUSES = [("prepared", "Prepared for external follow-up"), ("sent", "Marked as sent by staff"),
        ("acknowledged", "Acknowledged externally"), ("closed", "Closed")]
    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name="external_handoffs")
    organization_label = models.CharField(max_length=120)
    external_reference = models.CharField(max_length=120, blank=True)
    status = models.CharField(max_length=16, choices=STATUSES, default="prepared")
    note = models.CharField(max_length=500, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="handoffs_created")
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="handoffs_updated")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
