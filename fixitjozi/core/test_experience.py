"""Regression coverage for neighbourhood preferences, map scope and repair cycles."""
from io import BytesIO
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from PIL import Image
from django.contrib import admin
from .admin import ReportAdmin

from .models import Report, ReportUpdate, ResolutionFeedback, UserProfile
from .services import apply_staff_update


class ExperienceTests(TestCase):
    def setUp(self):
        self.media = TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        self.settings_override = override_settings(MEDIA_ROOT=self.media.name)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.resident = get_user_model().objects.create_user("local-resident")
        self.staff = get_user_model().objects.create_user("repair-staff", is_staff=True)
        self.profile = UserProfile.objects.create(auth_user=self.resident, phone="+27821111111")
        self.issue = Report.objects.create(user=self.profile, issue_type="roads", title="Pothole at the library",
            description="A deep pothole at the gate", address="Main Road, Halfway House, Midrand",
            neighbourhood="Halfway House", latitude=-25.9992, longitude=28.1263)

    def photo(self):
        output = BytesIO()
        image = Image.new("RGB", (80, 60), "#c4dfaf")
        image.save(output, "PNG")
        return SimpleUploadedFile("repair.png", output.getvalue(), content_type="image/png")

    def repair(self):
        self.client.force_login(self.staff)
        response = self.client.post(reverse("repair_evidence", args=[self.issue.reference_number]),
            {"note": "The road surface was repaired and the gate cleared.", "photo": self.photo()})
        self.issue.refresh_from_db()
        return response

    def confirm(self, answer="yes", version=None):
        self.client.force_login(self.resident)
        return self.client.post(reverse("report_feedback", args=[self.issue.reference_number]),
            {"is_resolved": answer, "resolution_version": self.issue.resolution_version if version is None else version})

    def test_neighbourhood_preference_is_account_bound_and_filters_home(self):
        Report.objects.create(issue_type="water", title="Vorna Valley water leak", description="Water running", neighbourhood="Vorna Valley", address="Midrand")
        self.client.force_login(self.resident)
        self.assertEqual(self.client.post(reverse("save_neighbourhood"), {"neighbourhood": "Halfway House"}).status_code, 302)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.neighbourhood, "Halfway House")
        home = self.client.get(reverse("home"))
        self.assertEqual(list(home.context["recent_reports"]), [self.issue])
        self.assertEqual(home.context["my_stats"]["open"], 1)
        other_browser = Client()
        other_browser.force_login(self.resident)
        self.assertEqual(other_browser.get(reverse("home")).context["neighbourhood"], "Halfway House")
        self.assertEqual(other_browser.get(reverse("report")).context["form"].initial["neighbourhood"], "Halfway House")

    def test_invalid_preference_is_not_saved_and_guests_cannot_save(self):
        self.assertEqual(self.client.post(reverse("save_neighbourhood"), {"neighbourhood": "Invented"}).status_code, 302)
        self.client.force_login(self.resident)
        self.client.post(reverse("save_neighbourhood"), {"neighbourhood": "Invented"})
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.neighbourhood, "")

    def test_public_home_and_pulse_work_without_an_account(self):
        for name in ["home", "pulse"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_pulse_filters_map_and_list_consistently(self):
        Report.objects.create(issue_type="water", title="Another water report", neighbourhood="Noordwyk", address="Midrand")
        response = self.client.get(reverse("pulse"), {"category": "roads", "neighbourhood": "Halfway House"})
        self.assertEqual(response.context["pulse_data"]["total"], 1)
        self.assertEqual(list(response.context["page_obj"]), [self.issue])
        self.assertEqual(response.context["pulse_data"]["reports"][0]["reference"], self.issue.reference_number)

    def test_pulse_keeps_unlocated_reports_in_list_and_excludes_outside_area(self):
        Report.objects.create(issue_type="water", title="Unlocated Midrand leak", address="Midrand")
        Report.objects.create(issue_type="roads", title="Cape Town issue", address="Cape Town", latitude=-33.92, longitude=18.42)
        data = self.client.get(reverse("api_pulse")).json()
        self.assertEqual((data["total"], data["located_total"]), (2, 1))
        self.assertNotIn(self.profile.phone, str(data))

    def test_nearby_matches_distance_category_and_open_status(self):
        Report.objects.create(issue_type="roads", title="Far away", address="Midrand", latitude=-26.05, longitude=28.20)
        Report.objects.create(issue_type="water", title="Different category", address="Midrand", latitude=-25.9992, longitude=28.1263)
        Report.objects.create(issue_type="roads", title="Old resolved issue", status="resolved", address="Midrand", latitude=-25.9992, longitude=28.1263)
        result = self.client.get(reverse("api_nearby"), {"category": "roads", "latitude": -25.9992, "longitude": 28.1263}).json()
        self.assertEqual(result["match_type"], "distance")
        self.assertEqual(len(result["results"]), 1)
        self.assertEqual(result["results"][0]["distance_metres"], 0)

    def test_nearby_excludes_the_report_being_edited(self):
        response = self.client.get(reverse("api_nearby"), {"category": "roads", "latitude": -25.9992,
            "longitude": 28.1263, "exclude": self.issue.reference_number})
        self.assertEqual(response.json()["results"], [])

    def test_neighbourhood_matches_do_not_claim_a_distance(self):
        result = self.client.get(reverse("api_nearby"), {"category": "roads", "neighbourhood": "Halfway House"}).json()
        self.assertEqual(result["match_type"], "neighbourhood")
        self.assertIsNone(result["results"][0]["distance_metres"])

    def test_invalid_nearby_location_is_rejected(self):
        for values in [{"latitude": "nan", "longitude": 28}, {"latitude": 200, "longitude": 28}, {"latitude": 0}, {}]:
            self.assertEqual(self.client.get(reverse("api_nearby"), {"category": "roads", **values}).status_code, 400)

    def test_nearby_suggestions_do_not_create_or_merge_reports(self):
        self.client.get(reverse("api_nearby"), {"category": "roads", "neighbourhood": "Halfway House"})
        self.assertEqual(Report.objects.count(), 1)
        self.assertEqual(self.issue.votes.count(), 0)

    def test_only_staff_can_record_repair_evidence(self):
        self.client.force_login(self.resident)
        response = self.client.post(reverse("repair_evidence", args=[self.issue.reference_number]), {"photo": self.photo(), "note": "Must not save"})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(self.issue.updates.exists())

    def test_repair_requires_a_real_photo_and_explanation(self):
        self.client.force_login(self.staff)
        for data in [{"note": "No photo here"}, {"note": "x", "photo": self.photo()},
                {"note": "Not a real image", "photo": SimpleUploadedFile("fake.png", b"not an image", content_type="image/png")}]:
            self.assertEqual(self.client.post(reverse("repair_evidence", args=[self.issue.reference_number]), data).status_code, 400)
        self.issue.refresh_from_db()
        self.assertEqual(self.issue.status, "logged")

    def test_repair_saves_sanitised_evidence_and_awaits_confirmation(self):
        self.assertEqual(self.repair().status_code, 302)
        self.assertEqual(self.issue.status, "resolved")
        update = self.issue.updates.get(kind="repair")
        self.assertEqual(update.actor, self.staff)
        self.assertTrue(update.photo.name.endswith(".jpg"))
        self.assertIsNotNone(self.issue.resolved_at)
        page = self.client.get(reverse("report_detail", args=[self.issue.reference_number]))
        self.assertFalse(page.context["resident_confirmed"])
        self.assertContains(page, "Awaiting resident confirmation.")
        self.assertContains(page, update.photo.url)

    def test_confirmation_adds_distinct_final_stage_and_updates_pulse(self):
        self.repair()
        self.confirm()
        page = self.client.get(reverse("report_detail", args=[self.issue.reference_number]))
        self.assertTrue(page.context["resident_confirmed"])
        self.assertEqual([stage["status"] for stage in page.context["timeline"] if stage["current"]], ["confirmed"])
        self.assertEqual(self.client.get(reverse("api_pulse")).json()["confirmed"], 1)

    def test_new_repair_needs_fresh_confirmation_and_keeps_old_evidence(self):
        self.repair()
        self.confirm()
        old_version = self.issue.resolution_version
        self.repair()
        self.assertEqual(self.issue.resolution_version, old_version + 1)
        self.assertEqual(self.issue.updates.filter(kind="repair").count(), 2)
        self.assertFalse(self.client.get(reverse("report_detail", args=[self.issue.reference_number])).context["resident_confirmed"])
        self.confirm(version=old_version)
        self.assertEqual(self.client.get(reverse("api_pulse")).json()["confirmed"], 0)

    def test_reopening_preserves_evidence_and_removes_confirmed_state(self):
        self.repair()
        self.confirm(answer="no")
        self.issue.refresh_from_db()
        self.assertEqual(self.issue.status, "in_progress")
        self.assertTrue(self.issue.updates.filter(kind="reopened").exists())
        self.assertEqual(self.issue.updates.filter(kind="repair").count(), 1)
        self.assertEqual(self.client.get(reverse("api_pulse")).json()["confirmed"], 0)

    def test_repair_review_waits_for_resolution_in_ui_and_direct_requests(self):
        self.client.force_login(self.resident)
        for status in ("logged", "assigned", "in_progress"):
            with self.subTest(status=status):
                self.issue.status = status
                self.issue.save(update_fields=["status"])
                page = self.client.get(reverse("report_detail", args=[self.issue.reference_number]))
                self.assertFalse(page.context["can_feedback"])
                self.assertContains(page, "Repair review becomes available after staff mark this issue resolved.")
                self.assertNotContains(page, 'class="feedback-panel"')
                response = self.confirm()
                self.assertEqual(response.status_code, 302)
                self.assertFalse(ResolutionFeedback.objects.exists())
                self.assertFalse(self.issue.updates.exists())
                self.issue.refresh_from_db()
                self.assertEqual(self.issue.status, status)

    def test_only_original_reporter_can_review_a_resolved_issue(self):
        self.repair()
        self.client.force_login(self.resident)
        page = self.client.get(reverse("report_detail", args=[self.issue.reference_number]))
        self.assertTrue(page.context["can_feedback"])
        self.assertContains(page, 'class="feedback-panel"')
        neighbour = get_user_model().objects.create_user("another-neighbour")
        self.client.force_login(neighbour)
        page = self.client.get(reverse("report_detail", args=[self.issue.reference_number]))
        self.assertFalse(page.context["can_feedback"])
        self.assertNotContains(page, 'class="feedback-panel"')
        response = self.client.post(reverse("report_feedback", args=[self.issue.reference_number]), {"is_resolved": "yes"})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(ResolutionFeedback.objects.exists())

    def test_status_only_resolution_does_not_invent_repair_evidence(self):
        apply_staff_update(self.issue, {"status": "resolved", "note": "Team reported the repair completed"}, self.staff)
        self.issue.refresh_from_db()
        page = self.client.get(reverse("report_detail", args=[self.issue.reference_number]))
        self.assertIsNone(page.context["current_repair"])
        self.assertContains(page, "No repair photo has been recorded")

    def test_repair_upload_retains_csrf_protection(self):
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(self.staff)
        self.assertEqual(browser.post(reverse("repair_evidence", args=[self.issue.reference_number]),
            {"photo": self.photo(), "note": "Repair complete"}).status_code, 403)

    def test_api_exposes_public_repair_evidence_without_staff_identity(self):
        self.repair()
        result = self.client.get(reverse("api_report", args=[self.issue.reference_number])).json()["report"]
        self.assertEqual(result["updates"][0]["kind"], "repair")
        self.assertTrue(result["updates"][0]["photo_url"])
        self.assertFalse(result["resolution"]["resident_confirmed"])
        self.assertNotIn("repair-staff", str(result))

    def test_admin_status_change_also_starts_a_new_resolution_cycle(self):
        self.repair()
        self.confirm()
        old_version = self.issue.resolution_version
        self.issue.status = "in_progress"
        self.issue.save()
        self.issue.status = "resolved"
        ReportAdmin(Report, admin.site).save_model(SimpleNamespace(user=self.staff), self.issue,
            SimpleNamespace(changed_data=["status"]), True)
        self.issue.refresh_from_db()
        self.assertEqual(self.issue.resolution_version, old_version + 1)
        self.assertFalse(self.client.get(reverse("report_detail", args=[self.issue.reference_number])).context["resident_confirmed"])
