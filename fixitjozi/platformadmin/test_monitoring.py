from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import OTP, PlatformAdministrator, PlatformAdministratorAudit, TeamAudit, TeamLoginAttempt
from core.roles import is_platform_administrator


class PlatformMonitoringViewsTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.bootstrap = User.objects.create_superuser("monitor-bootstrap", "", "Safe-demo-password-982!")
        self.operator = User.objects.create_user("monitor-operator", password="Safe-demo-password-982!")
        PlatformAdministrator.objects.create(user=self.operator, granted_by=self.bootstrap)
        self.client.force_login(self.operator)

    def test_incident_page_keeps_explicit_platform_membership_gate(self):
        User = get_user_model()
        superuser = User.objects.create_superuser("monitor-native-root", "", "Safe-demo-password-982!")
        staff = User.objects.create_user("monitor-staff", password="Safe-demo-password-982!", is_staff=True)
        for user in (superuser, staff):
            self.assertFalse(is_platform_administrator(user))
            self.client.force_login(user)
            self.assertEqual(self.client.get(reverse("platformadmin:incidents")).status_code, 403, user.username)
        self.client.force_login(self.operator)
        self.assertEqual(self.client.get(reverse("platformadmin:incidents")).status_code, 200)

    def test_security_filters_real_aggregates_without_rendering_private_identifiers(self):
        old = timezone.now() - timedelta(days=12)
        TeamLoginAttempt.objects.create(identity_hash="private-identity", ip_hash="private-ip")
        OTP.objects.create(phone="+27000000000", code="private-code", request_ip_hash="private-hash")
        old_login = TeamLoginAttempt.objects.create(identity_hash="old-identity", ip_hash="old-ip")
        TeamLoginAttempt.objects.filter(pk=old_login.pk).update(created_at=old)

        response = self.client.get(reverse("platformadmin:security"), {"type": "staff_login"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["failed_team_logins"], 1)
        all_events = self.client.get(reverse("platformadmin:security"))
        self.assertContains(all_events, "sa-svg-login")
        self.assertContains(all_events, "sa-svg-otp")
        self.assertEqual(response.context["otp_challenges"], 0)
        self.assertContains(response, "sa-security-svg")
        self.assertContains(response, "sa-svg-login")
        self.assertNotContains(response, "private-identity")
        self.assertNotContains(response, "private-ip")
        self.assertNotContains(response, "+27000000000")
        self.assertNotContains(response, "private-code")

        today = timezone.localdate().isoformat()
        response = self.client.get(reverse("platformadmin:security"), {"from": today, "to": today})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["failed_team_logins"], 1)

    def test_audit_search_action_filter_and_pagination_are_source_backed(self):
        PlatformAdministratorAudit.objects.create(actor=self.bootstrap, subject=self.operator, action="granted")
        TeamAudit.objects.create(actor=self.bootstrap, action="created", summary="Created a test account")
        TeamAudit.objects.create(actor=self.bootstrap, action="updated", summary="Edited unrelated record")

        response = self.client.get(reverse("platformadmin:audit"), {"action": "created", "q": "monitor-bootstrap"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["team_page"].paginator.count, 1)
        self.assertEqual(response.context["platform_page"].paginator.count, 0)
        self.assertNotContains(response, "Edited unrelated record")
        self.assertNotContains(response, "Created a test account")

    def test_technical_pages_and_incidents_show_truthful_unavailable_states(self):
        for name in ("health", "performance", "application_errors", "incidents", "recovery"):
            with self.subTest(page=name):
                response = self.client.get(reverse(f"platformadmin:{name}"))
                self.assertEqual(response.status_code, 200)
        health = self.client.get(reverse("platformadmin:health"))
        coverage = {item["label"]: item["count"] for item in health.context["coverage_summary"]}
        self.assertEqual(sum(coverage.values()), health.context["coverage_total"])
        self.assertEqual(coverage["Connected"], 4)
        self.assertEqual(coverage["Unknown"], 1)
        performance = self.client.get(reverse("platformadmin:performance"))
        for label in ("Insufficient data", "Request volume", "Response-time percentiles", "HTTP 5xx error rate", "Recorded requests"):
            self.assertContains(performance, label)
        errors = self.client.get(reverse("platformadmin:application_errors"))
        self.assertContains(errors, "Error occurrences over time")
        self.assertContains(errors, "No server-error occurrences were recorded")
