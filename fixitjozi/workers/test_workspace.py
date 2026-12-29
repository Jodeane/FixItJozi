from io import BytesIO
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from core.models import CommunityVerification, Report, TeamMember, UserProfile, Vote


class RepairWorkspaceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.worker = users.create_user("field-worker")
        cls.other = users.create_user("field-other-worker")
        cls.admin = users.create_user("field-admin", is_staff=True)
        cls.resident = users.create_user("field-resident")
        TeamMember.objects.create(user=cls.worker, role="worker", team="roads")
        TeamMember.objects.create(user=cls.other, role="worker")
        cls.profile = UserProfile.objects.create(auth_user=cls.resident, phone="+27821112220")
        cls.issue = Report.objects.create(title="Repair the library entrance", description="Broken road at the gate.",
            issue_type="roads", status="assigned", assigned_to=cls.worker, assigned_team="roads", address="Church Street, Midrand",
            latitude=-25.9992, longitude=28.1263, priority="high", priority_assessed_by=cls.admin, priority_assessed_at=timezone.now())
        cls.unassigned = Report.objects.create(title="Other team's private job assignment", issue_type="water", assigned_to=cls.other)

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        settings = override_settings(MEDIA_ROOT=temp.name)
        settings.enable()
        self.addCleanup(settings.disable)
        self.client.force_login(self.worker)

    def url(self, route="workers:job"):
        return reverse(route, args=[self.issue.reference_number])

    def test_job_screen_exposes_location_evidence_and_worker_only_controls(self):
        response = self.client.get(self.url())
        for text in ['id="worker-job-map"', "Broken road at the gate", 'id="job-evidence"', 'id="job-controls"', 'id="job-history"']:
            self.assertContains(response, text)
        self.assertContains(response, 'capture="environment"')
        self.assertContains(response, 'id="repair_note"')
        self.assertContains(response, 'id="id_note"')
        self.assertNotContains(response, 'name="priority"')
        self.assertNotContains(response, 'name="assigned_to"')

    def test_assignment_scope_is_enforced_for_detail_and_reassignment(self):
        self.assertEqual(self.client.get(reverse("workers:job", args=[self.unassigned.reference_number])).status_code, 404)
        Report.objects.filter(pk=self.issue.pk).update(assigned_to=self.other)
        self.assertEqual(self.client.get(self.url()).status_code, 404)
        self.assertEqual(self.client.post(self.url("workers:progress"), {"status": "in_progress", "note": "Trying to start old assignment."}).status_code, 403)

    def test_other_roles_cannot_enter_worker_job_screen(self):
        for user in [self.resident, self.admin]:
            self.client.force_login(user)
            self.assertEqual(self.client.get(self.url()).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(self.url()).status_code, 302)

    def test_queue_search_and_map_include_only_matching_assigned_jobs(self):
        response = self.client.get(reverse("workers:dashboard"), {"q": "Church Street"})
        self.assertContains(response, self.issue.title)
        self.assertNotContains(response, self.unassigned.title)
        self.assertEqual(len(response.context["job_map_data"]), 1)
        self.assertEqual(response.context["job_map_data"][0]["url"], self.url())
        self.assertNotContains(self.client.get(reverse("workers:dashboard"), {"q": "not-a-match"}), self.issue.title)

    def test_map_does_not_invent_coordinates_for_unlocated_jobs(self):
        Report.objects.filter(pk=self.issue.pk).update(latitude=None, longitude=None)
        response = self.client.get(self.url())
        self.assertEqual(response.context["job_map_data"], [])
        self.assertContains(response, "Church Street, Midrand")
        self.assertContains(response, "No map pin is available")
        self.assertNotContains(response, 'id="worker-job-map"')

    def test_invalid_progress_keeps_the_worker_screen_and_valid_progress_returns_to_it(self):
        response = self.client.post(self.url("workers:progress"), {"status": "in_progress", "note": ""})
        self.assertEqual(response.status_code, 400)
        self.assertTemplateUsed(response, "workers/job_detail.html")
        self.assertContains(response, 'id="job-controls"', status_code=400)
        self.assertRedirects(self.client.post(self.url("workers:progress"), {"status": "in_progress", "note": "Inspecting the broken gate surface."}), self.url())
        self.issue.refresh_from_db()
        self.assertEqual((self.issue.status, self.issue.priority), ("in_progress", "high"))

    def test_repair_requires_evidence_and_then_locks_completed_job_controls(self):
        response = self.client.post(self.url("workers:repair"), {"note": "Repaired the gate surface."})
        self.assertEqual(response.status_code, 400)
        self.assertTemplateUsed(response, "workers/job_detail.html")
        output = BytesIO()
        Image.new("RGB", (60, 40), "#bbcfaa").save(output, "PNG")
        image = SimpleUploadedFile("repair.png", output.getvalue(), content_type="image/png")
        response = self.client.post(self.url("workers:repair"), {"note": "Repaired the gate surface.", "photo": image}, follow=True)
        self.assertContains(response, "Awaiting resident confirmation")
        self.assertNotContains(response, 'id="repair-form"')
        self.issue.refresh_from_db()
        self.assertEqual((self.issue.status, self.issue.resolution_version, self.issue.priority), ("resolved", 1, "high"))
        self.assertTrue(self.issue.updates.get().photo)

    def test_worker_totals_remain_correct_with_multiple_supports_and_observations(self):
        CommunityVerification.objects.create(report=self.issue, user=self.profile, observed_at=timezone.now())
        Vote.objects.create(report=self.issue, user=self.profile)
        response = self.client.get(reverse("workers:dashboard"))
        self.assertEqual(response.context["counts"]["assigned"], 1)
        self.assertContains(response, "1 recent still-here observation")
        response = self.client.get(self.url())
        self.assertContains(response, "Community verification")
        self.assertNotContains(response, 'name="confirmed"')
