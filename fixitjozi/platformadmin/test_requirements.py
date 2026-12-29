from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from core.models import (OTP, PlatformAdministrator, PlatformAuditEvent,
    PlatformDispositionCandidate, PlatformEvidenceRecord, PlatformErrorEvent,
    PlatformIncident, PlatformPreservationHold, PlatformRequestMetric,
    PlatformRetentionRule, PlatformDataSubjectRequest)


class PlatformRequirementsWorkflowTests(TestCase):
    password = "Safe-demo-password-982!"

    def setUp(self):
        User = get_user_model()
        self.bootstrap = User.objects.create_superuser("requirements-bootstrap", "", self.password)
        self.operator = User.objects.create_user("requirements-operator", password=self.password)
        PlatformAdministrator.objects.create(user=self.operator, granted_by=self.bootstrap)
        self.client.force_login(self.operator)

    def add_operator(self, username):
        user = get_user_model().objects.create_user(username, password=self.password)
        PlatformAdministrator.objects.create(user=user, granted_by=self.bootstrap)
        return user

    def test_performance_percentiles_use_recorded_values_and_safe_route_names(self):
        values = [10, 20, 100, 1000]
        for duration in values:
            PlatformRequestMetric.objects.create(route_id="reports:detail", method="GET",
                status_code=500 if duration == 1000 else 200, duration_ms=duration)

        response = self.client.get(reverse("platformadmin:performance"), {"route": "reports:detail"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["p50"], 60)
        self.assertEqual(response.context["p95"], 1000)
        self.assertEqual(response.context["error_count"], 1)
        self.assertEqual(response.context["error_rate"], 25.0)
        route = response.context["route_rows"][0]
        self.assertEqual((route["p50_ms"], route["p95_ms"]), (60, 1000))
        self.assertContains(response, "reports:detail")
        self.assertNotContains(response, "reports/123")

    @override_settings(PLATFORM_TELEMETRY_ENABLED=False)
    def test_disabled_measurements_are_unavailable_not_zero_error_rate(self):
        response = self.client.get(reverse("platformadmin:performance"))
        self.assertEqual(response.context["collection_state"], "Unavailable")
        self.assertIsNone(response.context["error_rate"])
        self.assertIsNone(response.context["p50"])
        self.assertIsNone(response.context["p95"])

        errors = self.client.get(reverse("platformadmin:application_errors"))
        self.assertIsNone(errors.context["event_count"])
        self.assertContains(errors, "Unavailable")

    @override_settings(DEBUG=True)
    def test_platform_exceptions_return_a_sanitised_error_and_safe_group(self):
        with patch("platformadmin.views._health_checks", side_effect=RuntimeError("private failure detail")):
            response = self.client.get(reverse("platformadmin:health"))

        self.assertEqual(response.status_code, 500)
        self.assertNotIn("private failure detail", response.content.decode("utf-8"))
        event = PlatformErrorEvent.objects.get(route_id="platformadmin:health")
        self.assertEqual(event.exception_type, "RuntimeError")
        field_names = {field.name for field in PlatformErrorEvent._meta.fields}
        self.assertFalse({"message", "stack_trace", "request_body", "ip_address"} & field_names)

    def test_rejected_privileged_post_is_audited_with_route_but_without_payload(self):
        response = self.client.post(reverse("platformadmin:data_governance"), {
            "action": "retention", "category": "records", "duration_days": "-3",
            "authority": "policy", "approval_reference": "POL-1",
        })

        self.assertEqual(response.status_code, 400)
        event = PlatformAuditEvent.objects.get(action="request_rejected")
        self.assertEqual(event.actor_id, self.operator.pk)
        self.assertEqual(event.resource_ref, "data_governance")
        self.assertEqual(event.outcome, "rejected")
        self.assertNotIn("-3", event.summary)

    def test_privacy_request_can_be_tracked_through_completion_without_person_data(self):
        url = reverse("platformadmin:data_governance")
        response = self.client.post(url, {"action": "subject_request", "request_category": "access",
            "responsible_function": "Privacy governance", "status": "received"})
        self.assertEqual(response.status_code, 302)
        item = PlatformDataSubjectRequest.objects.get()
        self.assertEqual(item.reviewer_id, self.operator.pk)

        response = self.client.post(url, {"action": "subject_request_update", "request_id": item.pk,
            "status": "completed"})
        self.assertEqual(response.status_code, 302)
        item.refresh_from_db()
        self.assertEqual(item.status, "completed")
        self.assertIsNotNone(item.processed_at)
        self.assertEqual(item.reviewer_id, self.operator.pk)
        event = PlatformAuditEvent.objects.get(action="data_subject_request_updated")
        self.assertNotIn("phone", event.summary.lower())

    def test_retention_expiry_respects_active_hold_and_independent_release_review(self):
        url = reverse("platformadmin:data_governance")
        today = timezone.localdate()
        response = self.client.post(url, {"action": "retention", "category": "case-records",
            "duration_days": "30", "authority": "Approved policy",
            "effective_date": (today - timedelta(days=120)).isoformat(),
            "approval_reference": "POL-2026-1"})
        self.assertEqual(response.status_code, 302)
        rule = PlatformRetentionRule.objects.get(category="case-records")
        self.assertTrue(rule.is_approved)

        response = self.client.post(url, {"action": "disposition_candidate", "retention_rule": rule.pk,
            "evidence_reference": "REC-2026-0001",
            "record_created_at": (today - timedelta(days=90)).isoformat()})
        self.assertEqual(response.status_code, 302)
        candidate = PlatformDispositionCandidate.objects.get()
        response = self.client.get(url)
        self.assertContains(response, "Eligible for authorised disposition")

        response = self.client.post(url, {"action": "preservation_hold", "candidate_id": candidate.pk,
            "reason": "legal_hold", "authority_reference": "POL-2026-1",
            "evidence_reference": "HOLD-2026-1"})
        self.assertEqual(response.status_code, 302)
        hold = PlatformPreservationHold.objects.get()
        response = self.client.get(url)
        self.assertContains(response, "Preservation hold")

        self.assertEqual(self.client.post(url, {"action": "release_hold", "hold_id": hold.pk,
            "release_reference": "REL-2026-1"}).status_code, 400)
        hold.refresh_from_db()
        self.assertTrue(hold.active)

        reviewer = self.add_operator("requirements-reviewer")
        self.client.force_login(reviewer)
        response = self.client.post(url, {"action": "release_hold", "hold_id": hold.pk,
            "release_reference": "REL-2026-2"})
        self.assertEqual(response.status_code, 302)
        hold.refresh_from_db()
        self.assertFalse(hold.active)
        self.assertEqual(hold.released_by_id, reviewer.pk)
        self.assertContains(self.client.get(url), "Eligible for authorised disposition")

    def test_requirement_evidence_needs_a_different_administrator_to_pass(self):
        url = reverse("platformadmin:requirements")
        response = self.client.get(url)
        self.assertEqual(response.context["requirement_count"], 80)
        self.assertEqual(response.context["must_count"], 62)

        response = self.client.post(url, {"action": "record_evidence", "record_type": "requirement",
            "record_code": "FR-PLT-001", "result": "unverified", "verification_method": "Local test",
            "evidence_reference": "RUN-2026-01"})
        self.assertEqual(response.status_code, 302)
        record = PlatformEvidenceRecord.objects.get()
        self.assertFalse(record.supported_pass)

        response = self.client.post(url, {"action": "review_evidence", "evidence_id": record.pk,
            "decision": "passed", "evidence_reference": "RUN-2026-01"})
        self.assertEqual(response.status_code, 400)
        record.refresh_from_db()
        self.assertFalse(record.supported_pass)

        reviewer = self.add_operator("requirements-evidence-reviewer")
        self.client.force_login(reviewer)
        response = self.client.post(url, {"action": "review_evidence", "evidence_id": record.pk,
            "decision": "passed", "evidence_reference": "RUN-2026-01"})
        self.assertEqual(response.status_code, 302)
        record.refresh_from_db()
        self.assertTrue(record.supported_pass)

    def test_incident_requires_opaque_evidence_and_confirmation_for_confirmed_state(self):
        url = reverse("platformadmin:incidents")
        payload = {"action": "create_incident", "category": "privacy", "classification": "confirmed",
            "severity": "high", "status": "investigating", "evidence_reference": "INC-EVIDENCE-7"}
        response = self.client.post(url, payload)
        self.assertEqual(response.status_code, 400)
        self.assertFalse(PlatformIncident.objects.exists())

        payload["confirm_classification"] = "on"
        response = self.client.post(url, payload)
        self.assertEqual(response.status_code, 302)
        incident = PlatformIncident.objects.get()
        self.assertEqual(incident.classification, "confirmed")
        self.assertEqual(incident.evidence_reference, "INC-EVIDENCE-7")

    def test_resident_phone_identifiers_do_not_appear_in_admin_directory_or_audit_export(self):
        resident = get_user_model().objects.create_user("+27821234567", password=self.password,
            first_name="Private", last_name="Resident")
        PlatformAuditEvent.objects.create(actor=self.operator, subject=resident, category="account",
            action="account_updated", outcome="success", resource_type="staff_account",
            summary="Account status updated.")

        accounts = self.client.get(reverse("platformadmin:accounts"), {"role": "resident"})
        self.assertEqual(accounts.status_code, 200)
        self.assertNotContains(accounts, "+27821234567")
        self.assertNotContains(accounts, "Private Resident")
        self.assertContains(accounts, f"Resident account {resident.pk}")

        audit = self.client.get(reverse("platformadmin:audit"))
        self.assertEqual(audit.status_code, 200)
        self.assertNotContains(audit, "+27821234567")
        self.assertNotContains(audit, "Private Resident")
        export = self.client.get(reverse("platformadmin:audit"), {"export": "csv"})
        self.assertEqual(export.status_code, 200)
        self.assertNotIn("+27821234567", export.content.decode("utf-8"))

    def test_new_governance_routes_keep_the_explicit_platform_membership_gate(self):
        ordinary = get_user_model().objects.create_superuser("requirements-native-root", "", self.password)
        for route in ("governance", "access_review", "data_governance", "requirements", "recovery"):
            with self.subTest(route=route):
                self.client.force_login(ordinary)
                self.assertEqual(self.client.get(reverse(f"platformadmin:{route}")).status_code, 403)
        self.client.force_login(self.operator)
        self.assertEqual(self.client.get(reverse("platformadmin:access_review")).status_code, 200)

    def test_otp_delivery_is_not_inferred_from_challenge_record(self):
        self.assertEqual(OTP._meta.get_field("delivery_status").get_default(), "unknown")
        self.assertEqual(OTP._meta.get_field("verification_status").get_default(), "pending")
        field_names = {field.name for field in PlatformRequestMetric._meta.fields}
        self.assertFalse({"path", "query_string", "request_body", "ip_address", "user_id"} & field_names)
