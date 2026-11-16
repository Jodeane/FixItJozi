from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.urls import reverse
from unittest.mock import patch

from core.models import PlatformAdministrator, PlatformAdministratorAudit, TeamMember
from core.roles import is_platform_administrator, is_system_administrator, role_for


class PlatformRoleSeparationTests(TestCase):
    password = "Safe-demo-password-982!"

    def setUp(self):
        User = get_user_model()
        self.superuser = User.objects.create_superuser("platform-root", "", self.password)
        self.admin = User.objects.create_user("coj-manager", password=self.password, is_staff=True)
        TeamMember.objects.create(user=self.admin, role="admin")
        self.worker = User.objects.create_user("field-worker", password=self.password)
        TeamMember.objects.create(user=self.worker, role="worker")
        self.platform_only = User.objects.create_user("technical-operator", password=self.password)

    def provision(self, *args, **kwargs):
        with patch("core.management.commands.provision_platform_admin.getpass.getpass", return_value=self.password):
            return call_command("provision_platform_admin", *args, **kwargs)

    def test_superuser_keeps_operational_and_native_access_without_platform_membership(self):
        self.assertEqual(role_for(self.superuser), "admin")
        self.assertFalse(is_platform_administrator(self.superuser))
        self.client.force_login(self.superuser)
        self.assertEqual(self.client.get(reverse("platformadmin:dashboard")).status_code, 403)
        self.assertEqual(self.client.get("/admin/").status_code, 200)
        self.assertEqual(self.client.get(reverse("admin:core_platformadministrator_changelist")).status_code, 403)
        self.assertEqual(self.client.get(reverse("admin:auth_user_changelist")).status_code, 403)
        self.assertEqual(self.client.get(reverse("administration:dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("administration:users")).status_code, 403)
        self.assertEqual(self.client.post(reverse("administration:users"), {}).status_code, 403)

    def test_coj_admin_and_worker_are_denied_platform_routes(self):
        for user in (self.admin, self.worker):
            with self.subTest(role=role_for(user)):
                self.client.force_login(user)
                self.assertEqual(self.client.get(reverse("platformadmin:dashboard")).status_code, 403)
                self.assertEqual(self.client.get(reverse("platformadmin:health")).status_code, 403)

    def test_explicitly_marked_platform_user_gets_technical_pages_without_operational_access(self):
        PlatformAdministrator.objects.create(user=self.platform_only, granted_by=self.superuser)
        self.client.force_login(self.platform_only)
        for name in ("dashboard", "health", "accounts", "account_create", "audit", "security", "recovery",
            "compliance", "about", "departments", "department_create", "teams", "team_create", "team_edit",
            "memberships", "geography", "follow_ups"):
            kwargs = {"team_id": 1} if name == "team_edit" else {}
            # Detail routes need a real object; the registry seed provides the roads team.
            if name == "team_edit":
                from core.models import Team
                kwargs["team_id"] = Team.objects.get(code="roads").pk
            with self.subTest(page=name):
                self.assertEqual(self.client.get(reverse(f"platformadmin:{name}", kwargs=kwargs)).status_code, 200)
        self.assertEqual(role_for(self.platform_only), "resident")
        self.assertEqual(self.client.get(reverse("administration:dashboard")).status_code, 403)

    def test_native_admin_exposes_platform_audit_models_only_to_marked_superusers(self):
        PlatformAdministrator.objects.create(user=self.superuser, granted_by=self.superuser)
        self.client.force_login(self.superuser)
        self.assertEqual(self.client.get(reverse("admin:core_platformadministratoraudit_changelist")).status_code, 200)

    def test_team_login_supports_an_explicit_platform_only_account(self):
        PlatformAdministrator.objects.create(user=self.platform_only, granted_by=self.superuser)
        response = self.client.post(reverse("accounts:team_login"), {
            "username": self.platform_only.username, "password": self.password,
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], reverse("platformadmin:dashboard"))
        self.assertEqual(self.client.get(reverse("platformadmin:dashboard")).status_code, 200)

    def test_coj_account_routes_cannot_create_accounts_even_with_injected_system_role(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("administration:users"), {
            "username": "created-by-coj", "first_name": "Demo", "last_name": "Worker",
            "email": "worker@example.invalid", "role": "worker", "team": "roads",
            "password1": self.password, "password2": self.password,
            "is_platform_administrator": "on",
        })
        self.assertEqual(response.status_code, 403)
        self.assertFalse(get_user_model().objects.filter(username="created-by-coj").exists())

    def test_provision_command_bootstraps_audits_and_revokes_access(self):
        self.provision("grant", self.platform_only.username,
            actor=self.superuser.username, bootstrap=True)
        event = PlatformAdministratorAudit.objects.get()
        self.assertEqual((event.actor, event.subject, event.action), (self.superuser, self.platform_only, "granted"))
        self.assertTrue(is_platform_administrator(self.platform_only))

        self.provision("grant", self.superuser.username,
            actor=self.platform_only.username)
        self.provision("revoke", self.platform_only.username,
            actor=self.superuser.username)
        self.platform_only.refresh_from_db()
        self.assertFalse(is_platform_administrator(self.platform_only))
        self.assertEqual(list(PlatformAdministratorAudit.objects.order_by("created_at").values_list("action", flat=True)),
            ["granted", "granted", "revoked"])

    def test_revocation_takes_effect_for_an_existing_authenticated_session(self):
        self.provision("grant", self.superuser.username,
            actor=self.superuser.username, bootstrap=True)
        self.provision("grant", self.platform_only.username,
            actor=self.superuser.username)
        self.client.force_login(self.platform_only)
        self.assertEqual(self.client.get(reverse("platformadmin:dashboard")).status_code, 200)
        self.provision("revoke", self.platform_only.username,
            actor=self.superuser.username)
        self.assertEqual(self.client.get(reverse("platformadmin:dashboard")).status_code, 403)

    def test_only_platform_actor_can_grant_after_bootstrap_and_last_admin_is_protected(self):
        with self.assertRaises(CommandError):
            self.provision("grant", self.platform_only.username,
                actor=self.admin.username)
        self.provision("grant", self.platform_only.username,
            actor=self.superuser.username, bootstrap=True)
        with self.assertRaises(CommandError):
            self.provision("revoke", self.platform_only.username,
                actor=self.platform_only.username)

    def test_dedicated_system_account_is_created_without_operational_permissions(self):
        from core.management.commands.provision_platform_admin import getpass
        with patch("core.management.commands.provision_platform_admin.getpass.getpass",
            side_effect=[self.password, "Distinct-System-Password-846!", "Distinct-System-Password-846!"]):
            call_command("provision_system_admin", "create", "separate-system-operator",
                actor=self.superuser.username, bootstrap=True)
        system_user = get_user_model().objects.get(username="separate-system-operator")
        self.assertTrue(is_system_administrator(system_user))
        self.assertFalse(system_user.is_staff)
        self.assertFalse(system_user.is_superuser)
        self.assertEqual(role_for(system_user), "resident")
        self.client.force_login(system_user)
        self.assertEqual(self.client.get(reverse("platformadmin:dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("administration:dashboard")).status_code, 403)
        self.assertEqual(self.client.patch(reverse("api_status", args=["missing-reference"]),
            data="{}", content_type="application/json").status_code, 403)

    def test_overview_uses_five_primary_sections_and_four_real_summary_cards(self):
        PlatformAdministrator.objects.create(user=self.platform_only, granted_by=self.superuser)
        self.client.force_login(self.platform_only)
        response = self.client.get(reverse("platformadmin:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content.count(b'class="sa-nav-group"'), 4)
        self.assertEqual(response.content.count(b'class="sa-kpi"'), 4)
        for section in (b"Overview", b"People &amp; Access", b"Organisation", b"System &amp; Security", b"Settings"):
            self.assertIn(section, response.content)

    def test_people_directory_filters_by_role_status_and_organisation(self):
        PlatformAdministrator.objects.create(user=self.platform_only, granted_by=self.superuser)
        self.client.force_login(self.platform_only)
        response = self.client.get(reverse("platformadmin:accounts"), {"role": "worker", "status": "active"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.worker.username)
        self.assertNotContains(response, self.admin.username)

    def test_provision_command_authenticates_the_named_operator(self):
        with patch("core.management.commands.provision_platform_admin.getpass.getpass", return_value="wrong-password"):
            with self.assertRaises(CommandError):
                call_command("provision_platform_admin", "grant", self.platform_only.username,
                    actor=self.superuser.username, bootstrap=True)
        self.assertFalse(is_platform_administrator(self.platform_only))
        self.assertFalse(PlatformAdministratorAudit.objects.exists())

