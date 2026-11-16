"""Regression tests for resident authentication and the reporting lifecycle."""

from datetime import timedelta
from io import BytesIO
from tempfile import TemporaryDirectory
from unittest.mock import patch
import wave

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .models import OTP, Report, ReportUpdate, ResolutionFeedback, UserProfile
from .services import deliver_otp


@override_settings(DEBUG=True)
class OTPLoginTests(TestCase):
    phone = "+27821234567"

    def setUp(self):
        cache.clear()
        self.delivery = patch("accounts.views.resident.deliver_otp").start()
        self.addCleanup(patch.stopall)

    def send_code(self, **extra):
        response = self.client.post(reverse("login"), {"action": "send", "phone": "0821234567", **extra})
        self.assertIn(response.status_code, (200, 302))
        self.assertTrue(self.delivery.called)
        return str(self.delivery.call_args.args[1])

    def verify(self, code, **extra):
        return self.client.post(reverse("login"), {"action": "verify", "code": code, **extra})

    def assert_logged_out(self, client=None):
        self.assertNotIn("_auth_user_id", (client or self.client).session)

    def test_phone_is_normalized_and_code_is_hashed_without_creating_account(self):
        code = self.send_code()
        otp = OTP.objects.get(phone=self.phone)
        self.assertEqual(len(code), 6)
        self.assertTrue(code.isdigit())
        self.assertNotEqual(otp.code, code)
        self.assertTrue(check_password(code, otp.code))
        self.assertFalse(get_user_model().objects.exists())
        self.assertFalse(UserProfile.objects.exists())
        self.assert_logged_out()

    def test_valid_code_creates_linked_account_and_authenticated_session(self):
        response = self.verify(self.send_code())
        self.assertEqual(response.status_code, 302)
        profile = UserProfile.objects.get(phone=self.phone)
        self.assertEqual(str(profile.auth_user_id), self.client.session["_auth_user_id"])
        self.assertTrue(OTP.objects.get(phone=self.phone).is_verified)

    def test_invalid_phone_never_delivers_a_code(self):
        for phone in ("", "12345", "not-a-phone", "+12025550123"):
            with self.subTest(phone=phone):
                self.client.post(reverse("login"), {"action": "send", "phone": phone})
        self.delivery.assert_not_called()
        self.assertFalse(OTP.objects.exists())

    def test_otp_is_never_rendered_into_the_login_page(self):
        code = self.send_code()
        self.assertNotContains(self.client.get(reverse("login")), code)

    def test_wrong_code_does_not_create_or_authenticate_user(self):
        code = self.send_code()
        self.verify("111111" if code != "111111" else "222222")
        self.assert_logged_out()
        self.assertFalse(get_user_model().objects.exists())
        self.assertEqual(OTP.objects.get(phone=self.phone).attempts, 1)

    def test_expired_code_is_rejected(self):
        code = self.send_code()
        OTP.objects.filter(phone=self.phone).update(created_at=timezone.now() - timedelta(seconds=120))
        self.verify(code)
        self.assert_logged_out()
        self.assertFalse(get_user_model().objects.exists())

    def test_code_is_accepted_just_before_two_minute_expiry(self):
        code = self.send_code()
        now = timezone.now()
        OTP.objects.filter(phone=self.phone).update(created_at=now - timedelta(seconds=119))
        with patch("accounts.views.resident.timezone.now", return_value=now):
            self.verify(code)
        self.assertIn("_auth_user_id", self.client.session)

    def test_code_screen_has_resend_and_no_developer_notice_or_team_link(self):
        self.send_code()
        response = self.client.get(reverse("login"))
        self.assertContains(response, "Resend code")
        self.assertContains(response, 'data-code-expiry=')
        self.assertNotContains(response, "Django terminal")
        self.assertNotContains(response, "Team sign in")
        self.assertNotContains(response, "5 minutes")

    def test_code_cannot_be_used_in_another_browser_session(self):
        code = self.send_code()
        other_browser = Client()
        other_browser.post(reverse("login"), {"action": "verify", "code": code})
        self.assert_logged_out(other_browser)
        self.assertFalse(OTP.objects.get(phone=self.phone).is_verified)

    def test_used_code_cannot_be_replayed_after_logout(self):
        code = self.send_code()
        self.verify(code)
        self.client.post(reverse("logout"))
        self.verify(code)
        self.assert_logged_out()
        self.assertEqual(get_user_model().objects.count(), 1)

    def test_resend_is_blocked_during_cooldown(self):
        self.send_code()
        self.client.post(reverse("login"), {"action": "resend"})
        self.assertEqual(self.delivery.call_count, 1)
        self.assertEqual(OTP.objects.count(), 1)

    def test_resend_invalidates_the_previous_code(self):
        old_code = self.send_code()
        old_otp = OTP.objects.get(phone=self.phone)
        OTP.objects.filter(pk=old_otp.pk).update(created_at=timezone.now() - timedelta(seconds=61))
        self.client.post(reverse("login"), {"action": "resend"})
        self.assertEqual(self.delivery.call_count, 2)
        latest = OTP.objects.filter(phone=self.phone).latest("created_at")
        self.assertNotEqual(latest.pk, old_otp.pk)
        replacement = str(self.delivery.call_args.args[1])
        if replacement != old_code:
            self.verify(old_code)
            self.assert_logged_out()
        self.verify(replacement)
        self.assertIn("_auth_user_id", self.client.session)

    def test_failed_attempt_limit_also_blocks_the_correct_code(self):
        code = self.send_code()
        wrong_code = "111111" if code != "111111" else "222222"
        for _ in range(5):
            self.verify(wrong_code)
        self.verify(code)
        self.assert_logged_out()
        self.assertFalse(get_user_model().objects.exists())

    def test_external_next_url_cannot_redirect_the_resident(self):
        unsafe = "https://example.invalid/steal-session"
        code = self.send_code(next=unsafe)
        response = self.verify(code, next=unsafe)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].startswith("/"))
        self.assertNotIn("example.invalid", response["Location"])

    def test_safe_next_returns_to_the_original_task_after_verification(self):
        destination = reverse("report")
        code = self.send_code(next=destination)
        response = self.verify(code, next=destination)
        self.assertEqual(response["Location"], destination)

    def test_returning_resident_reuses_existing_account(self):
        self.verify(self.send_code())
        original_user = self.client.session["_auth_user_id"]
        self.client.post(reverse("logout"))
        OTP.objects.update(created_at=timezone.now() - timedelta(seconds=61))
        self.verify(self.send_code())
        self.assertEqual(self.client.session["_auth_user_id"], original_user)
        self.assertEqual(get_user_model().objects.count(), 1)
        self.assertEqual(UserProfile.objects.count(), 1)

    def test_hourly_send_limit_prevents_unlimited_resends(self):
        self.send_code()
        for _ in range(4):
            OTP.objects.update(created_at=timezone.now() - timedelta(seconds=61))
            self.client.post(reverse("login"), {"action": "resend"})
        self.assertEqual(self.delivery.call_count, 5)
        OTP.objects.update(created_at=timezone.now() - timedelta(seconds=61))
        self.client.post(reverse("login"), {"action": "resend"})
        self.assertEqual(self.delivery.call_count, 5)

    def test_post_requires_csrf_token(self):
        response = Client(enforce_csrf_checks=True).post(reverse("login"), {"action": "send", "phone": self.phone})
        self.assertEqual(response.status_code, 403)
        self.delivery.assert_not_called()

    def test_unknown_login_action_returns_a_validation_error(self):
        response = self.client.post(reverse("login"), {"action": "not-an-action"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["phone_form"].non_field_errors())
        self.delivery.assert_not_called()

    def test_disabled_account_cannot_sign_in_with_a_valid_code(self):
        self.verify(self.send_code())
        user = get_user_model().objects.get()
        user.is_active = False
        user.save(update_fields=["is_active"])
        self.client.post(reverse("logout"))
        OTP.objects.update(created_at=timezone.now() - timedelta(seconds=61))
        self.verify(self.send_code())
        self.assert_logged_out()
        self.assertEqual(get_user_model().objects.count(), 1)

    @override_settings(DEBUG=False, OTP_DELIVERY_BACKEND="console")
    def test_terminal_otp_delivery_is_disabled_outside_local_development(self):
        with self.assertNoLogs("fixitjozi.otp"):
            with self.assertRaises(ImproperlyConfigured):
                deliver_otp(self.phone, "123456")


class ReportingWorkflowTests(TestCase):
    def setUp(self):
        cache.clear()
        self.resident = get_user_model().objects.create_user(username="+27821234567")
        self.profile = UserProfile.objects.create(auth_user=self.resident, phone="+27821234567")
        self.other_user = get_user_model().objects.create_user(username="+27827654321")
        self.other_profile = UserProfile.objects.create(auth_user=self.other_user, phone="+27827654321")
        self.staff = get_user_model().objects.create_user(username="city-staff", is_staff=True)
        self.media_dir = TemporaryDirectory()
        self.addCleanup(self.media_dir.cleanup)
        self.media_override = override_settings(MEDIA_ROOT=self.media_dir.name)
        self.media_override.enable()
        self.addCleanup(self.media_override.disable)

    def report_data(self, **extra):
        return {
            "issue_type": "roads", "subcategory": "Pothole",
            "title": "Deep pothole outside the library",
            "description": "A deep pothole is blocking the left lane outside the library entrance.",
            "address": "25 Main Road, Johannesburg",
            "latitude": "", "longitude": "", **extra,
        }

    def create_report(self, **extra):
        data = self.report_data(**{"user": self.profile, **extra})
        data["latitude"] = data["latitude"] or None
        data["longitude"] = data["longitude"] or None
        return Report.objects.create(**data)

    def login_resident(self):
        self.client.force_login(self.resident)

    def test_guest_cannot_submit_a_report(self):
        response = self.client.post(reverse("report"), self.report_data())
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response["Location"])
        self.assertFalse(Report.objects.exists())

    def test_submission_saves_all_fields_ownership_and_initial_history(self):
        self.login_resident()
        response = self.client.post(reverse("report"), self.report_data())
        self.assertEqual(response.status_code, 302)
        report = Report.objects.get()
        self.assertEqual(report.user, self.profile)
        self.assertEqual(report.title, self.report_data()["title"])
        self.assertEqual(report.priority, "unreviewed")
        self.assertEqual(report.address, "25 Main Road, Johannesburg")
        self.assertEqual(report.subcategory, "Pothole")
        self.assertEqual(report.status, "logged")
        self.assertTrue(report.reference_number)
        self.assertEqual(report.updates.get().status, "logged")
        self.assertIn(report.reference_number, response["Location"])

    def test_invalid_submission_preserves_entered_values_and_saves_nothing(self):
        self.login_resident()
        response = self.client.post(reverse("report"), self.report_data(issue_type="invented"))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        self.assertContains(response, "Deep pothole outside the library")
        self.assertFalse(Report.objects.exists())

    def test_location_requires_an_address_or_a_complete_coordinate_pair(self):
        self.login_resident()
        for values in ({"address": ""}, {"address": "", "latitude": "-26.20", "longitude": ""}, {"latitude": "NaN", "longitude": "28.04"}, {"latitude": "-100", "longitude": "28.04"}):
            with self.subTest(values=values):
                response = self.client.post(reverse("report"), self.report_data(**values))
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context["form"].errors)
        self.assertFalse(Report.objects.exists())

    def test_valid_coordinates_can_be_used_without_an_address(self):
        self.login_resident()
        response = self.client.post(reverse("report"), self.report_data(address="", latitude="-26.2041", longitude="28.0473"))
        self.assertEqual(response.status_code, 302)
        report = Report.objects.get()
        self.assertAlmostEqual(report.latitude, -26.2041)
        self.assertAlmostEqual(report.longitude, 28.0473)

    def test_uploaded_photo_is_saved_and_visible_on_report_detail(self):
        self.login_resident()
        content = BytesIO()
        Image.new("RGB", (8, 8), "gold").save(content, format="PNG")
        photo = SimpleUploadedFile("pothole.png", content.getvalue(), content_type="image/png")
        self.client.post(reverse("report"), self.report_data(photo=photo))
        report = Report.objects.get()
        self.assertTrue(report.photo.storage.exists(report.photo.name))
        response = self.client.get(reverse("report_detail", args=[report.reference_number]))
        self.assertContains(response, report.photo.url)

    def test_non_image_upload_is_rejected(self):
        self.login_resident()
        fake = SimpleUploadedFile("photo.png", b"This is not a photo.", content_type="image/png")
        response = self.client.post(reverse("report"), self.report_data(photo=fake))
        self.assertEqual(response.status_code, 200)
        self.assertIn("photo", response.context["form"].errors)
        self.assertFalse(Report.objects.exists())

    def test_voice_note_alone_can_provide_the_report_details(self):
        self.login_resident()
        content = BytesIO()
        with wave.open(content, "wb") as recording:
            recording.setnchannels(1)
            recording.setsampwidth(2)
            recording.setframerate(8000)
            recording.writeframes(b"\x00\x00" * 800)
        audio = SimpleUploadedFile("recording.wav", content.getvalue(), content_type="audio/wav")
        response = self.client.post(reverse("report"), self.report_data(description="", voice_note=audio))
        self.assertEqual(response.status_code, 302)
        report = Report.objects.get()
        self.assertTrue(report.voice_note.storage.exists(report.voice_note.name))
        self.assertContains(self.client.get(reverse("report_detail", args=[report.reference_number])), report.voice_note.url)

    def test_invalid_audio_and_missing_report_details_are_rejected(self):
        self.login_resident()
        audio = SimpleUploadedFile("recording.wav", b"Not audio", content_type="audio/wav")
        response = self.client.post(reverse("report"), self.report_data(voice_note=audio))
        self.assertIn("voice_note", response.context["form"].errors)
        response = self.client.post(reverse("report"), self.report_data(description=""))
        self.assertIn("description", response.context["form"].errors)
        self.assertFalse(Report.objects.exists())

    def test_real_reference_lookup_returns_persisted_data(self):
        report = self.create_report()
        ReportUpdate.objects.create(report=report, status="logged", note="Report received.")
        response = self.client.get(reverse("track_lookup"), {"ref": report.reference_number.lower()})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["found"])
        self.assertEqual(data["ref"], report.reference_number)
        self.assertEqual(data["description"], report.description)
        self.assertEqual(data["status"], "logged")
        self.assertNotIn(self.profile.phone, response.content.decode())

    def test_tracking_page_displays_report_and_unknown_reference_has_clear_result(self):
        report = self.create_report()
        self.assertContains(self.client.get(reverse("track"), {"ref": report.reference_number}), report.title)
        missing = self.client.get(reverse("track_lookup"), {"ref": "JHB-NOT-REAL"})
        self.assertFalse(missing.json()["found"])

    def test_my_reports_contains_only_the_current_residents_reports(self):
        own = self.create_report(title="Resident's own report")
        other = self.create_report(user=self.other_profile, title="Another resident's private list entry")
        self.login_resident()
        reports = self.client.get(reverse("home")).context["my_reports"]
        self.assertIn(own, reports)
        self.assertNotIn(other, reports)

    def test_community_search_and_category_filters_use_database(self):
        matching = self.create_report(title="Library pothole needs fixing")
        self.create_report(issue_type="water", title="Water pipe near school")
        response = self.client.get(reverse("community"), {"q": "Library", "category": "roads"})
        self.assertContains(response, matching.title)
        self.assertNotContains(response, "Water pipe near school")

    def test_votes_are_persisted_per_user_and_toggle_without_duplicates(self):
        report = self.create_report()
        self.login_resident()
        endpoint = reverse("vote_report", args=[report.reference_number])
        self.assertEqual(self.client.post(endpoint).status_code, 302)
        self.assertEqual(report.votes.count(), 1)
        self.client.post(endpoint)
        self.assertEqual(report.votes.count(), 0)
        self.client.post(endpoint)
        self.assertEqual(report.votes.count(), 1)
        self.client.force_login(self.other_user)
        self.client.post(endpoint)
        self.assertEqual(report.votes.count(), 2)

    def test_guests_cannot_vote_and_get_does_not_change_votes(self):
        report = self.create_report()
        endpoint = reverse("vote_report", args=[report.reference_number])
        self.assertEqual(self.client.post(endpoint).status_code, 302)
        self.login_resident()
        self.assertEqual(self.client.get(endpoint).status_code, 405)
        self.assertEqual(report.votes.count(), 0)

    def test_resident_cannot_change_staff_status(self):
        report = self.create_report()
        self.login_resident()
        response = self.client.post(reverse("staff_update", args=[report.reference_number]), {"status": "resolved", "note": "Pretending to be staff."})
        self.assertIn(response.status_code, (302, 403))
        report.refresh_from_db()
        self.assertEqual(report.status, "logged")
        self.assertFalse(report.updates.exists())

    def test_staff_update_persists_status_and_public_history(self):
        report = self.create_report()
        self.client.force_login(self.staff)
        endpoint = reverse("staff_update", args=[report.reference_number])
        response = self.client.post(endpoint, {"status": "in_progress", "note": "Repair team dispatched."})
        self.assertEqual(response.status_code, 302)
        report.refresh_from_db()
        self.assertEqual(report.status, "in_progress")
        self.assertEqual(report.updates.get().note, "Repair team dispatched.")
        self.assertContains(self.client.get(reverse("report_detail", args=[report.reference_number])), "Repair team dispatched.")

    def test_invalid_staff_status_cannot_be_saved(self):
        report = self.create_report()
        self.client.force_login(self.staff)
        self.client.post(reverse("staff_update", args=[report.reference_number]), {"status": "invented", "note": "This must not save."})
        report.refresh_from_db()
        self.assertEqual(report.status, "logged")
        self.assertFalse(report.updates.exists())

    def test_owner_can_reopen_an_unfixed_resolved_issue_with_saved_feedback(self):
        report = self.create_report(status="resolved")
        self.login_resident()
        response = self.client.post(reverse("report_feedback", args=[report.reference_number]), {"is_resolved": "no"})
        self.assertEqual(response.status_code, 302)
        report.refresh_from_db()
        self.assertEqual(report.status, "in_progress")
        self.assertFalse(ResolutionFeedback.objects.get(report=report, user=self.profile).is_resolved)
        self.assertEqual(report.updates.latest("created_at").status, "in_progress")

    def test_progress_does_not_invent_skipped_stages_and_reopened_issue_is_not_resolved(self):
        report = self.create_report(status="resolved")
        ReportUpdate.objects.create(report=report, status="logged", note="Report received.")
        ReportUpdate.objects.create(report=report, status="resolved", note="Repair marked complete.")
        endpoint = reverse("report_detail", args=[report.reference_number])
        stages = {step["status"]: step for step in self.client.get(endpoint).context["timeline"]}
        self.assertTrue(stages["logged"]["reached"])
        self.assertFalse(stages["assigned"]["reached"])
        self.assertFalse(stages["in_progress"]["reached"])
        self.assertTrue(stages["resolved"]["current"])
        self.login_resident()
        self.client.post(reverse("report_feedback", args=[report.reference_number]), {"is_resolved": "no"})
        stages = {step["status"]: step for step in self.client.get(endpoint).context["timeline"]}
        self.assertTrue(stages["logged"]["reached"])
        self.assertFalse(stages["assigned"]["reached"])
        self.assertTrue(stages["in_progress"]["current"])
        self.assertFalse(stages["resolved"]["reached"])
        self.assertTrue(report.updates.filter(status="resolved").exists())

    def test_other_resident_cannot_submit_owner_resolution_feedback(self):
        report = self.create_report(status="resolved")
        self.client.force_login(self.other_user)
        self.client.post(reverse("report_feedback", args=[report.reference_number]), {"is_resolved": "no"})
        report.refresh_from_db()
        self.assertEqual(report.status, "resolved")
        self.assertFalse(ResolutionFeedback.objects.exists())

    def test_confirming_resolution_is_saved_without_duplicate_feedback(self):
        report = self.create_report(status="resolved")
        self.login_resident()
        endpoint = reverse("report_feedback", args=[report.reference_number])
        self.client.post(endpoint, {"is_resolved": "yes"})
        self.client.post(endpoint, {"is_resolved": "yes"})
        report.refresh_from_db()
        self.assertEqual(report.status, "resolved")
        self.assertEqual(ResolutionFeedback.objects.filter(report=report, user=self.profile).count(), 1)
        self.assertTrue(ResolutionFeedback.objects.get(report=report).is_resolved)

    def test_public_dashboard_totals_reflect_real_reports(self):
        self.create_report()
        self.create_report(status="resolved")
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["stats"]["total"], 2)
        self.assertEqual(response.context["stats"]["resolved"], 1)

    def test_public_pages_render_with_an_empty_database(self):
        for page in ("landing", "home", "login", "track", "community", "dashboard"):
            with self.subTest(page=page):
                self.assertEqual(self.client.get(reverse(page)).status_code, 200)

    def test_mutating_report_action_requires_csrf_even_for_authenticated_user(self):
        report = self.create_report()
        protected = Client(enforce_csrf_checks=True)
        protected.force_login(self.resident)
        response = protected.post(reverse("vote_report", args=[report.reference_number]))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(report.votes.count(), 0)
