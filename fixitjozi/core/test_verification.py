from datetime import timedelta
import json

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import CommunityVerification, Report, ResolutionFeedback, TeamMember, UserProfile, Vote
from .queries import report_queryset
from .verification import current_observations, record_observation


class CommunityVerificationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.owner = users.create_user("verification-reporter")
        cls.neighbour = users.create_user("verification-neighbour")
        cls.admin = users.create_user("verification-admin", is_staff=True)
        cls.worker = users.create_user("verification-worker")
        TeamMember.objects.create(user=cls.worker, role="worker")
        cls.profile = UserProfile.objects.create(auth_user=cls.owner, phone="+27821110001")
        cls.neighbour_profile = UserProfile.objects.create(auth_user=cls.neighbour, phone="+27821110002")
        cls.issue = Report.objects.create(user=cls.profile, title="Broken drain in Vorna Valley", issue_type="water", address="Main Road, Midrand")

    def observe(self, value=True, version=0):
        return record_observation(self.issue, self.neighbour, value, version)

    def api(self, payload, client=None):
        return (client or self.client).post(reverse("api_verify", args=[self.issue.reference_number]), json.dumps(payload), content_type="application/json")

    def test_repeating_an_observation_counts_one_neighbour_and_does_not_add_support(self):
        self.observe()
        self.observe()
        self.assertEqual(CommunityVerification.objects.count(), 1)
        self.assertEqual(report_queryset().get(pk=self.issue.pk).community_count, 1)
        self.assertFalse(Vote.objects.exists())
        self.assertFalse(self.issue.updates.exists())

    def test_withdrawal_is_idempotent_and_preserves_observation_history(self):
        self.observe(False)
        self.assertFalse(CommunityVerification.objects.exists())
        self.observe()
        previous = CommunityVerification.objects.get().observed_at
        self.observe(False)
        self.observe(False)
        self.assertEqual(report_queryset().get(pk=self.issue.pk).community_count, 0)
        self.assertEqual(CommunityVerification.objects.get().observed_at, previous)

    def test_only_other_residents_can_verify_in_html_api_and_service(self):
        for user in [self.owner, self.admin, self.worker]:
            with self.subTest(user=user.username):
                self.client.force_login(user)
                self.assertEqual(self.client.post(reverse("residents:verify_issue", args=[self.issue.reference_number]), {"confirmed": "yes", "resolution_version": 0}).status_code, 403)
                self.assertEqual(self.api({"confirmed": True, "resolution_version": 0}).status_code, 403)
                with self.assertRaises(PermissionDenied):
                    record_observation(self.issue, user, True, 0)

    def test_guest_reads_counts_but_cannot_write_and_get_has_no_side_effect(self):
        self.assertEqual(self.api({"confirmed": True, "resolution_version": 0}).status_code, 401)
        self.assertEqual(self.client.get(reverse("api_verify", args=[self.issue.reference_number])).status_code, 405)
        self.assertEqual(self.client.post(reverse("residents:verify_issue", args=[self.issue.reference_number]), {}).status_code, 302)
        self.assertContains(self.client.get(reverse("report_detail", args=[self.issue.reference_number])), "Sign in to add an observation")
        self.assertFalse(CommunityVerification.objects.exists())

    def test_api_strictly_validates_state_version_and_unknown_fields(self):
        self.client.force_login(self.neighbour)
        for payload in [{"confirmed": "true", "resolution_version": 0}, {"confirmed": True, "resolution_version": True},
                {"confirmed": True}, {"confirmed": True, "resolution_version": 0, "user": self.profile.pk}]:
            self.assertEqual(self.api(payload).status_code, 400)
        self.assertFalse(CommunityVerification.objects.exists())

    def test_stale_repair_version_is_rejected_without_attaching_old_feedback_to_new_repair(self):
        self.issue.resolution_version = 1
        self.issue.save()
        self.client.force_login(self.neighbour)
        response = self.api({"confirmed": True, "resolution_version": 0})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "stale_repair")
        response = self.client.post(reverse("residents:verify_issue", args=[self.issue.reference_number]), {"confirmed": "yes", "resolution_version": 0}, follow=True)
        self.assertContains(response, "The repair information changed")
        self.assertFalse(CommunityVerification.objects.exists())

    def test_expired_observation_can_be_refreshed(self):
        self.observe()
        CommunityVerification.objects.update(observed_at=timezone.now() - timedelta(days=31))
        self.assertFalse(current_observations(self.issue).exists())
        self.assertEqual(report_queryset().get(pk=self.issue.pk).community_count, 0)
        self.observe()
        self.assertEqual(current_observations(self.issue).count(), 1)
        self.assertEqual(CommunityVerification.objects.count(), 1)

    def test_new_repair_version_resets_counts_but_preserves_previous_observation(self):
        self.observe()
        self.issue.resolution_version = 1
        self.issue.save()
        self.assertEqual(report_queryset().get(pk=self.issue.pk).community_count, 0)
        self.observe(version=1)
        self.assertEqual(CommunityVerification.objects.count(), 2)
        self.assertEqual(report_queryset().get(pk=self.issue.pk).community_count, 1)

    def test_neighbour_observation_does_not_overwrite_reporter_confirmation_status_or_priority(self):
        self.issue.status = "resolved"
        self.issue.priority = "high"
        self.issue.save()
        feedback = ResolutionFeedback.objects.create(report=self.issue, user=self.profile, is_resolved=True)
        self.observe()
        self.issue.refresh_from_db()
        feedback.refresh_from_db()
        self.assertEqual((self.issue.status, self.issue.priority, feedback.is_resolved), ("resolved", "high", True))
        response = self.client.get(reverse("report_detail", args=[self.issue.reference_number]))
        self.assertContains(response, "Flagged for administrator review")
        self.assertContains(response, "Resident confirmed this repair")

    def test_public_api_exposes_aggregates_and_own_state_without_neighbour_identity(self):
        self.client.force_login(self.neighbour)
        response = self.api({"confirmed": True, "resolution_version": 0})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["report"]["community_verification"]["confirmed_by_me"])
        self.client.logout()
        response = self.client.get(reverse("api_report", args=[self.issue.reference_number]))
        self.assertEqual(response.json()["report"]["community_verification"]["count"], 1)
        self.assertFalse(response.json()["report"]["community_verification"]["confirmed_by_me"])
        self.assertNotContains(response, self.neighbour.username)
        self.assertNotContains(response, self.neighbour_profile.phone)

    def test_admin_review_filter_includes_only_repaired_issues_with_current_observations(self):
        self.observe()
        self.client.force_login(self.admin)
        url = reverse("administration:dashboard") + "?community_review=1"
        self.assertNotContains(self.client.get(url), self.issue.title)
        self.issue.status = "resolved"
        self.issue.save()
        self.assertContains(self.client.get(url), self.issue.title)
        self.observe(False)
        self.assertNotContains(self.client.get(url), self.issue.title)

    def test_inactive_accounts_do_not_contribute_to_current_counts(self):
        self.observe()
        self.neighbour.is_active = False
        self.neighbour.save()
        self.assertEqual(report_queryset().get(pk=self.issue.pk).community_count, 0)

    def test_support_joins_do_not_multiply_neighbour_or_vote_counts(self):
        self.observe()
        Vote.objects.create(report=self.issue, user=self.profile)
        Vote.objects.create(report=self.issue, user=self.neighbour_profile)
        issue = report_queryset().get(pk=self.issue.pk)
        self.assertEqual((issue.community_count, issue.vote_count), (1, 2))

    def test_database_enforces_one_observation_per_person_and_repair_attempt(self):
        self.observe()
        with self.assertRaises(IntegrityError), transaction.atomic():
            CommunityVerification.objects.create(report=self.issue, user=self.neighbour_profile, observed_at=timezone.now())

    def test_cookie_writes_require_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.neighbour)
        self.assertEqual(self.api({"confirmed": True, "resolution_version": 0}, client).status_code, 403)

    def test_html_confirm_and_withdraw_use_the_signed_in_neighbour(self):
        self.client.force_login(self.neighbour)
        url = reverse("residents:verify_issue", args=[self.issue.reference_number])
        response = self.client.post(url, {"confirmed": "yes", "resolution_version": 0}, follow=True)
        self.assertContains(response, "Your observation is included")
        self.assertEqual(CommunityVerification.objects.get().user, self.neighbour_profile)
        self.client.post(url, {"confirmed": "no", "resolution_version": 0})
        self.assertFalse(current_observations(self.issue).exists())
