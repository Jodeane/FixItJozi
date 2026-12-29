"""Exercise API contracts, edits and external-service failure paths without live calls."""
from datetime import timedelta
from io import BytesIO
import json
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import URLError
import uuid

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .geocoding import GeocodingBusy, GeocodingError, search_locations
from .models import OTP, Report, ReportUpdate, ServiceGate, Team, TeamMember, UserProfile, Vote
from .services import DeliveryError, deliver_otp


class ApiTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("resident")
        self.profile = UserProfile.objects.create(auth_user=self.user, phone="+27820000001")
        self.staff = get_user_model().objects.create_user("staff", is_staff=True)
        self.worker = get_user_model().objects.create_user("worker")
        TeamMember.objects.create(user=self.worker, role="worker", team="roads", team_record=Team.objects.get(code="roads"))
        self.issue = Report.objects.create(user=self.profile, issue_type="roads", title="Pothole near the clinic",
            description="Deep pothole in the entrance", address="Vorna Valley, Midrand", neighbourhood="Vorna Valley")
        self.data = {"issue_type": "water", "title": "Water leak by the library", "description": "Pipe leaking onto the pavement",
            "address": "Church Street, Midrand", "neighbourhood": "Halfway House"}

    def post_report(self, data=None, **headers):
        return self.client.post(reverse("api_reports"), data=json.dumps(self.data if data is None else data),
            content_type="application/json", **headers)

    def test_public_list_filters_paginates_and_excludes_private_accounts(self):
        response = self.client.get(reverse("api_reports"), {"neighbourhood": "Vorna Valley", "q": "clinic", "page_size": 1})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["pagination"]["total"], 1)
        self.assertEqual(response.json()["results"][0]["reference"], self.issue.reference_number)
        self.assertNotContains(response, self.profile.phone)
        self.assertNotContains(response, '"assigned_to"')

    def test_invalid_pagination_filters_and_methods_are_json(self):
        for params in [{"page": 0}, {"page_size": 100}, {"page": "x"}, {"category": "bad"}, {"sort": "bad"}]:
            self.assertEqual(self.client.get(reverse("api_reports"), params).status_code, 400)
        self.assertEqual(self.client.get(reverse("api_reports"), {"page": 999}).status_code, 404)
        response = self.client.delete(reverse("api_reports"))
        self.assertEqual(response.status_code, 405)
        self.assertEqual(response["Allow"], "GET, POST")

    def test_sign_in_is_required_for_submission_and_mine(self):
        self.assertEqual(self.post_report().status_code, 401)
        self.assertEqual(self.client.get(reverse("api_reports"), {"mine": "true"}).status_code, 401)

    def test_submission_validates_and_returns_saved_history(self):
        self.client.force_login(self.user)
        response = self.post_report()
        self.assertEqual(response.status_code, 201)
        item = response.json()["report"]
        saved = Report.objects.get(reference_number=item["reference"])
        self.assertEqual(saved.user, self.profile)
        self.assertEqual(item["updates"][0]["status"], "logged")
        self.assertEqual(saved.updates.get().actor, self.user)
        self.assertEqual(self.client.get(response["Location"]).json()["report"]["reference"], saved.reference_number)

    def test_submission_key_prevents_duplicates_and_cannot_be_used_by_another_resident(self):
        self.client.force_login(self.user)
        key = str(uuid.uuid4())
        first = self.post_report(HTTP_IDEMPOTENCY_KEY=key)
        repeated = self.post_report(HTTP_IDEMPOTENCY_KEY=key)
        self.assertEqual((first.status_code, repeated.status_code), (201, 200))
        self.assertEqual(first.json()["report"]["reference"], repeated.json()["report"]["reference"])
        self.assertEqual(Report.objects.filter(submission_key=key).count(), 1)
        self.client.force_login(self.staff)
        self.assertEqual(self.post_report(HTTP_IDEMPOTENCY_KEY=key).status_code, 409)

    def test_bad_json_unknown_fields_and_missing_evidence_are_rejected(self):
        self.client.force_login(self.user)
        for value in ["{", "[]", '{"title": {}}']:
            self.assertEqual(self.client.post(reverse("api_reports"), value, content_type="application/json").status_code, 400)
        self.assertEqual(self.post_report({**self.data, "status": "resolved"}).json()["error"]["code"], "unknown_fields")
        self.assertEqual(self.post_report({**self.data, "description": ""}).status_code, 400)
        self.assertEqual(self.post_report({**self.data, "latitude": "nan", "longitude": 28}).status_code, 400)

    def test_api_writes_enforce_csrf(self):
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(self.user)
        self.assertEqual(browser.post(reverse("api_reports"), self.data).json()["error"]["code"], "csrf_failed")
        token = browser.get(reverse("api_session")).json()["csrf_token"]
        response = browser.post(reverse("api_reports"), json.dumps(self.data), content_type="application/json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 201)

    def test_support_sets_the_requested_state_without_duplicate_votes(self):
        self.client.force_login(self.user)
        url = reverse("api_support", args=[self.issue.reference_number])
        for _ in range(2):
            self.assertEqual(self.client.post(url, '{"supported":true}', content_type="application/json").json()["support_count"], 1)
        self.assertEqual(Vote.objects.count(), 1)
        self.client.post(url, '{"supported":false}', content_type="application/json")
        self.assertFalse(Vote.objects.exists())
        self.assertEqual(self.client.post(url, '{"supported":"true"}', content_type="application/json").status_code, 400)

    def test_only_staff_can_publish_status_and_assign_work(self):
        url = reverse("api_status", args=[self.issue.reference_number])
        data = {"status": "assigned", "note": "Team will inspect the pothole.", "assigned_to": self.worker.pk, "assigned_team": "roads"}
        self.client.force_login(self.user)
        self.assertEqual(self.client.patch(url, json.dumps(data), content_type="application/json").status_code, 403)
        self.client.force_login(self.staff)
        response = self.client.patch(url, json.dumps(data), content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.issue.refresh_from_db()
        self.assertEqual((self.issue.status, self.issue.assigned_to, self.issue.assigned_team), ("assigned", self.worker, "roads"))
        self.assertEqual(self.issue.updates.get().actor, self.staff)
        self.assertNotContains(response, '"assigned_to"')

    def test_assignment_rejects_non_staff_and_status_updates_need_a_note(self):
        self.client.force_login(self.staff)
        url = reverse("api_status", args=[self.issue.reference_number])
        for data in [{"status": "resolved", "note": ""}, {"status": "assigned", "note": "Inspect soon", "assigned_to": self.user.pk}]:
            self.assertEqual(self.client.patch(url, json.dumps(data), content_type="application/json").status_code, 400)
        self.issue.refresh_from_db()
        self.assertEqual(self.issue.status, "logged")

    def test_mine_is_limited_to_signed_in_owner(self):
        Report.objects.create(issue_type="roads", title="Another public issue", description="No owner", address="Midrand")
        self.client.force_login(self.user)
        response = self.client.get(reverse("api_reports"), {"mine": "true"})
        self.assertEqual(response.json()["pagination"]["total"], 1)

    def test_report_edit_is_limited_to_owner_and_logged_status(self):
        url = reverse("edit_report", args=[self.issue.reference_number])
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.user)
        response = self.client.post(url, self.data)
        self.assertEqual(response.status_code, 302)
        self.issue.refresh_from_db()
        self.assertEqual(self.issue.title, self.data["title"])
        self.assertEqual(self.issue.updates.get().actor, self.user)
        self.issue.status = "assigned"
        self.issue.save()
        self.client.post(url, {**self.data, "title": "Must not be saved"})
        self.issue.refresh_from_db()
        self.assertEqual(self.issue.title, self.data["title"])

    def test_edit_keeps_existing_photo_without_new_upload_or_description(self):
        with TemporaryDirectory() as media, override_settings(MEDIA_ROOT=media):
            output = BytesIO()
            Image.new("RGB", (30, 30)).save(output, format="PNG")
            self.issue.photo.save("evidence.png", SimpleUploadedFile("evidence.png", output.getvalue()))
            name = self.issue.photo.name
            self.client.force_login(self.user)
            response = self.client.post(reverse("edit_report", args=[self.issue.reference_number]), {**self.data, "description": ""})
            self.assertEqual(response.status_code, 302)
            self.issue.refresh_from_db()
            self.assertEqual(self.issue.photo.name, name)

    def test_staff_queue_update_returns_to_selected_queue(self):
        self.client.force_login(self.staff)
        response = self.client.post(reverse("staff_update", args=[self.issue.reference_number]),
            {"status": "assigned", "note": "Team to inspect the site", "next": "/dashboard/?status=logged"})
        self.assertEqual(response["Location"], "/dashboard/?status=logged")

    def test_public_pages_and_health_respond_and_include_security_policy(self):
        for name in ["landing", "how_it_works", "api_docs", "api_categories", "api_stats", "health"]:
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 200, name)
            self.assertIn("Content-Security-Policy", response)
        self.assertEqual(self.client.get(reverse("health")).json(), {"status": "ok"})

    @override_settings(DEBUG=False)
    def test_missing_pages_offer_recovery_and_unknown_api_paths_return_json(self):
        self.assertContains(self.client.get("/no-such-page/"), "Go to home", status_code=404)
        self.assertEqual(self.client.get("/api/v1/no-such-endpoint/").json()["error"]["code"], "http_404")


class LocationSearchTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = get_user_model().objects.create_user("location-resident")
        self.client.force_login(self.user)

    @patch("core.geocoding.urlopen")
    def test_search_limits_results_to_midrand_and_uses_cache(self, request):
        payload = {"features": [
            {"geometry": {"coordinates": [28.1263, -25.9992]}, "properties": {"name": "Library", "city": "Midrand"}},
            {"geometry": {"coordinates": [18.42, -33.92]}, "properties": {"name": "Far away"}}]}
        request.return_value.__enter__.return_value = BytesIO(json.dumps(payload).encode())
        first = search_locations("library")
        self.assertEqual(len(first), 1)
        self.assertIn("Midrand", first[0]["label"])
        self.assertEqual(search_locations("LIBRARY"), first)
        request.assert_called_once()
        self.assertIn("Midrand", request.call_args.args[0].full_url)
        self.assertEqual(ServiceGate.objects.count(), 1)

    def test_shared_gate_returns_retry_information(self):
        ServiceGate.objects.create(name="geocoding", next_allowed_at=timezone.now() + timedelta(seconds=10))
        response = self.client.get(reverse("api_locations"), {"q": "unmatched address xyz"})
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response["Retry-After"], "2")

    @patch("core.geocoding.urlopen", side_effect=URLError("offline"))
    def test_provider_failure_has_a_manual_location_fallback(self, request):
        response = self.client.get(reverse("api_locations"), {"q": "unmatched address xyz"})
        self.assertEqual(response.status_code, 503)
        self.assertIn("address", response.json()["error"]["message"])

    @patch("core.geocoding.urlopen", side_effect=URLError("offline"))
    def test_provider_failure_can_suggest_a_labelled_local_reference(self, request):
        response = self.client.get(reverse("api_locations"), {"q": "Carlswald"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["results"][0]["approximate"])

    def test_search_requires_sign_in_and_rejects_short_queries(self):
        self.assertEqual(self.client.get(reverse("api_locations"), {"q": "ab"}).status_code, 400)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("api_locations"), {"q": "Carlswald"}).status_code, 401)


class DeliveryTests(TestCase):
    @override_settings(OTP_DELIVERY_BACKEND="twilio", TWILIO_ACCOUNT_SID="ACexample", TWILIO_AUTH_TOKEN="secret", TWILIO_FROM_NUMBER="+27820000000")
    @patch("core.services.urlopen")
    def test_twilio_sends_an_authenticated_request(self, request):
        request.return_value.__enter__.return_value = BytesIO(b'{"sid":"SMexample","status":"queued"}')
        deliver_otp("+27820000001", "123456")
        sent = request.call_args.args[0]
        self.assertEqual(sent.method, "POST")
        self.assertTrue(sent.get_header("Authorization").startswith("Basic "))
        self.assertIn(b"123456", sent.data)

    @override_settings(OTP_DELIVERY_BACKEND="twilio", TWILIO_ACCOUNT_SID="ACexample", TWILIO_AUTH_TOKEN="secret", TWILIO_FROM_NUMBER="+27820000000")
    @patch("core.services.urlopen", side_effect=URLError("offline"))
    def test_twilio_failure_does_not_fall_back_to_console(self, request):
        with patch("core.services.logger.info") as console, self.assertRaises(DeliveryError):
            deliver_otp("+27820000001", "123456")
        console.assert_not_called()

    @override_settings(DEBUG=True)
    @patch("accounts.views.resident.deliver_otp")
    def test_refresh_after_send_or_wrong_code_does_not_repeat_mutation(self, delivery):
        response = self.client.post(reverse("login"), {"action": "send", "phone": "0820000001"})
        self.assertEqual(response.status_code, 302)
        self.client.get(response["Location"])
        self.client.get(response["Location"])
        self.assertEqual(delivery.call_count, 1)
        sent = delivery.call_args.args[1]
        response = self.client.post(reverse("login"), {"action": "verify", "code": "111111" if sent != "111111" else "222222"})
        self.client.get(response["Location"])
        self.client.get(response["Location"])
        self.assertEqual(OTP.objects.get().attempts, 1)

    @override_settings(DEBUG=True, OTP_MAX_SENDS_PER_IP=1)
    @patch("accounts.views.resident.deliver_otp")
    def test_ip_limit_survives_cache_clear_and_blocks_new_phone(self, delivery):
        self.client.post(reverse("login"), {"action": "send", "phone": "0820000001"})
        cache.clear()
        self.client.post(reverse("login"), {"action": "send", "phone": "0820000002"})
        self.assertEqual(delivery.call_count, 1)
