"""Priority belongs to administrators across every reporting entry point."""
import importlib
import json
from unittest.mock import patch

from django.apps import apps
from django.contrib.admin.sites import AdminSite
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone

from .admin import ReportAdmin
from .forms import ReportForm, StatusUpdateForm, WorkerUpdateForm
from .models import Report, ReportUpdate, TeamMember, UserProfile
from .presentation import detail_context
from .roles import apply_role
from .services import apply_staff_update, create_report


class PriorityPolicyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.resident = users.create_user("priority-resident")
        cls.admin = users.create_user("priority-admin", is_staff=True)
        cls.worker = users.create_user("priority-worker")
        apply_role(cls.worker, "worker")
        TeamMember.objects.create(user=cls.worker, role="worker", team="roads")
        cls.profile = UserProfile.objects.create(auth_user=cls.resident, phone="+27820000199")
        cls.data = {"issue_type": "roads", "title": "Pothole outside the clinic", "description": "A deep hole blocks the driveway.",
            "address": "Vorna Valley, Midrand", "neighbourhood": "Vorna Valley"}
        cls.issue = Report.objects.create(user=cls.profile, **cls.data)

    def assess(self, priority="high"):
        return apply_staff_update(self.issue, {"status": "logged", "priority": priority, "note": "Assessment after checking the reported impact."}, self.admin)

    def test_resident_form_has_no_priority_and_new_report_awaits_assessment(self):
        form = ReportForm(self.data)
        self.assertNotIn("priority", form.fields)
        self.assertTrue(form.is_valid(), form.errors)
        issue, created = create_report(form, self.profile)
        self.assertTrue(created)
        self.assertEqual(issue.priority, "unreviewed")
        self.assertIsNone(issue.priority_assessed_by)
        self.assertIsNone(issue.priority_assessed_at)
        self.assertNotIn("priority", WorkerUpdateForm().fields)
        self.assertIn("priority", StatusUpdateForm().fields)

    def test_resident_html_rejects_forged_priority(self):
        self.client.force_login(self.resident)
        before = Report.objects.count()
        response = self.client.post(reverse("residents:report"), {**self.data, "priority": "high"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Priority is assessed by an administrator")
        self.assertEqual(Report.objects.count(), before)

    def test_api_submission_rejects_even_low_or_empty_priority(self):
        self.client.force_login(self.resident)
        for value in ["low", "high", ""]:
            with self.subTest(value=value):
                response = self.client.post(reverse("api_reports"), json.dumps({**self.data, "priority": value}), content_type="application/json")
                self.assertEqual(response.status_code, 403)
                self.assertEqual(response.json()["error"]["code"], "admin_priority_required")

    def test_admin_assessment_is_saved_with_actor_time_and_historical_value(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("administration:progress", args=[self.issue.reference_number]),
            {"status": "logged", "priority": "high", "note": "Serious road hazard reported at the entrance."})
        self.assertEqual(response.status_code, 302)
        self.issue.refresh_from_db()
        self.assertEqual(self.issue.priority, "high")
        self.assertEqual(self.issue.priority_assessed_by, self.admin)
        self.assertIsNotNone(self.issue.priority_assessed_at)
        update = self.issue.updates.get()
        self.assertEqual((update.kind, update.priority, update.actor), ("priority", "high", self.admin))
        self.assess("medium")
        self.assertEqual(list(self.issue.updates.values_list("priority", flat=True)), ["high", "medium"])

    def test_admin_api_can_assess_all_three_priorities_and_rejects_invalid_values(self):
        self.client.force_login(self.admin)
        url = reverse("api_status", args=[self.issue.reference_number])
        for value in ["low", "medium", "high"]:
            response = self.client.patch(url, json.dumps({"status": "logged", "priority": value, "note": "Reviewed the reported impact."}), content_type="application/json")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["report"]["priority"], value)
        for value in ["urgent", "unreviewed"]:
            self.assertEqual(self.client.patch(url, json.dumps({"status": "logged", "priority": value, "note": "Reviewed the reported impact."}), content_type="application/json").status_code, 400)

    def test_resident_cannot_assess_via_admin_or_api_status_routes(self):
        self.client.force_login(self.resident)
        payload = {"status": "logged", "priority": "high", "note": "Trying to change the assessment."}
        self.assertEqual(self.client.post(reverse("administration:progress", args=[self.issue.reference_number]), payload).status_code, 403)
        self.assertEqual(self.client.patch(reverse("api_status", args=[self.issue.reference_number]), json.dumps(payload), content_type="application/json").status_code, 403)

    def test_worker_cannot_assess_through_html_api_repair_or_service(self):
        self.issue.assigned_to = self.worker
        self.issue.status = "assigned"
        self.issue.save()
        self.client.force_login(self.worker)
        payload = {"status": "in_progress", "priority": "high", "note": "Working on the assigned pothole."}
        for route in ["workers:progress", "workers:repair"]:
            self.assertEqual(self.client.post(reverse(route, args=[self.issue.reference_number]), payload).status_code, 403)
        self.assertEqual(self.client.patch(reverse("api_status", args=[self.issue.reference_number]), json.dumps(payload), content_type="application/json").status_code, 403)
        with self.assertRaises(PermissionDenied):
            apply_staff_update(self.issue, payload, self.worker)
        self.issue.refresh_from_db()
        self.assertEqual(self.issue.priority, "unreviewed")

    def test_worker_progress_preserves_admin_assessment(self):
        issue = self.assess()
        assessed_at = issue.priority_assessed_at
        issue.assigned_to = self.worker
        issue.status = "assigned"
        issue.save()
        result = apply_staff_update(issue, {"status": "in_progress", "note": "Started the assigned repair."}, self.worker)
        self.assertEqual((result.priority, result.priority_assessed_by, result.priority_assessed_at), ("high", self.admin, assessed_at))
        self.assertEqual(result.updates.last().priority, "")

    def test_resident_edit_preserves_assessment_and_rejects_forgery(self):
        self.assess()
        self.client.force_login(self.resident)
        url = reverse("residents:edit_report", args=[self.issue.reference_number])
        self.assertEqual(self.client.post(url, {**self.data, "title": "Corrected pothole location"}).status_code, 302)
        self.issue.refresh_from_db()
        self.assertEqual(self.issue.priority, "high")
        response = self.client.post(url, {**self.data, "priority": "low"})
        self.assertContains(response, "Priority is assessed by an administrator")
        self.issue.refresh_from_db()
        self.assertEqual(self.issue.priority, "high")

    def test_admin_assessment_during_resident_edit_validation_is_not_overwritten(self):
        original = ReportForm.is_valid

        def assess_during_validation(form):
            valid = original(form)
            self.assess()
            return valid

        self.client.force_login(self.resident)
        with patch.object(ReportForm, "is_valid", autospec=True, side_effect=assess_during_validation):
            response = self.client.post(reverse("residents:edit_report", args=[self.issue.reference_number]), self.data)
        self.assertEqual(response.status_code, 302)
        self.issue.refresh_from_db()
        self.assertEqual((self.issue.priority, self.issue.priority_assessed_by), ("high", self.admin))

    def test_priority_change_does_not_replace_status_milestone_date(self):
        logged = ReportUpdate.objects.create(report=self.issue, status="logged", note="Report received.")
        issue = self.assess()
        request = RequestFactory().get("/")
        request.user = self.resident
        context = detail_context(request, issue)
        self.assertEqual(context["timeline"][0]["date"], logged.created_at)

    def test_tracking_and_queue_show_pending_then_admin_assessed_priority(self):
        response = self.client.get(reverse("report_detail", args=[self.issue.reference_number]))
        self.assertContains(response, "Awaiting assessment")
        self.assess()
        response = self.client.get(reverse("report_detail", args=[self.issue.reference_number]))
        self.assertContains(response, "Priority assessed by a project administrator")
        self.assertNotContains(response, 'name="priority"')
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("administration:dashboard")), 'name="priority"')

    def test_database_rejects_unknown_priority(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Report.objects.filter(pk=self.issue.pk).update(priority="urgent")

    def test_builtin_admin_audits_assessment_and_reset(self):
        request = RequestFactory().post("/admin/")
        request.user = self.admin
        model_admin = ReportAdmin(Report, AdminSite())
        self.issue.priority = "high"
        form = type("ChangedForm", (), {"changed_data": ["priority"]})()
        model_admin.save_model(request, self.issue, form, True)
        self.issue.refresh_from_db()
        self.assertEqual(self.issue.priority_assessed_by, self.admin)
        self.assertEqual(self.issue.updates.last().priority, "high")
        self.issue.priority = "unreviewed"
        model_admin.save_model(request, self.issue, form, True)
        self.issue.refresh_from_db()
        self.assertIsNone(self.issue.priority_assessed_at)
        self.assertEqual(self.issue.updates.last().priority, "unreviewed")

    def test_legacy_migration_preserves_old_priority_without_treating_it_as_admin_assessed(self):
        Report.objects.filter(pk=self.issue.pk).update(priority="high")
        resolved = Report.objects.create(status="resolved", priority="high", **self.data)
        assessed = Report.objects.create(priority="medium", priority_assessed_by=self.admin, priority_assessed_at=timezone.now(), **self.data)
        migration = importlib.import_module("core.migrations.0011_queue_legacy_priorities_for_assessment")
        migration.queue_legacy_priorities(apps, None)
        self.issue.refresh_from_db()
        self.assertEqual(self.issue.priority, "unreviewed")
        self.assertEqual(self.issue.updates.get().priority, "high")
        resolved.refresh_from_db()
        assessed.refresh_from_db()
        self.assertEqual((resolved.priority, assessed.priority), ("high", "medium"))
