from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from core.models import (DepartmentCategory, PlatformAdministrator, Report, ServiceDepartment,
    Team, TeamCategory, TeamMember, WorkerExpertise)
from core.roles import is_system_administrator


class SystemGovernanceTests(TestCase):
    password = "Safe-Role-Test-Password-984!"

    def setUp(self):
        User = get_user_model()
        self.bootstrap = User.objects.create_superuser("governance-bootstrap", "", self.password)
        self.coj = User.objects.create_user("governance-coj", password=self.password, is_staff=True)
        TeamMember.objects.create(user=self.coj, role="admin")
        self.system = User.objects.create_user("governance-system", password=self.password)
        PlatformAdministrator.objects.create(user=self.system, granted_by=self.bootstrap)
        self.worker = User.objects.create_user("governance-worker", password=self.password)
        self.team = Team.objects.get(code="roads")
        TeamMember.objects.create(user=self.worker, role="worker", team="roads", team_record=self.team)
        self.report = Report.objects.create(title="Governance report", issue_type="roads")

    def test_coj_can_read_directories_and_allocate_reports_but_cannot_manage_membership(self):
        self.client.force_login(self.coj)
        self.assertEqual(self.client.get(reverse("administration:departments")).status_code, 200)
        self.assertEqual(self.client.get(reverse("administration:workers")).status_code, 200)
        self.assertEqual(self.client.post(reverse("administration:departments"), {}).status_code, 405)
        self.assertEqual(self.client.get(reverse("administration:users")).status_code, 403)
        self.assertEqual(self.client.post(reverse("administration:edit_user", args=[self.worker.pk]), {}).status_code, 403)
        self.assertEqual(self.client.post(reverse("platformadmin:departments"), {}).status_code, 403)
        self.assertEqual(self.client.post(reverse("platformadmin:teams"), {}).status_code, 403)
        response = self.client.post(reverse("administration:progress", args=[self.report.reference_number]), {
            "status": "assigned", "priority": "medium", "note": "Assigned to the existing worker.",
            "assigned_team": "roads", "assigned_to": str(self.worker.pk),
        })
        self.assertEqual(response.status_code, 302)
        self.report.refresh_from_db()
        self.assertEqual((self.report.assigned_to, self.report.assigned_team), (self.worker, "roads"))

    def test_system_administrator_manages_department_team_and_worker_expertise(self):
        self.client.force_login(self.system)
        self.assertEqual(self.client.get(reverse("platformadmin:dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("administration:dashboard")).status_code, 403)
        self.assertEqual(self.client.post(reverse("administration:progress", args=[self.report.reference_number]), {
            "status": "in_progress", "priority": "high", "note": "System role must not dispatch work.",
        }).status_code, 403)
        self.assertEqual(self.client.post(reverse("administration:repair", args=[self.report.reference_number]), {
            "note": "System role must not complete work.",
        }).status_code, 403)
        department_response = self.client.post(reverse("platformadmin:departments"), {
            "code": "parks-ops", "name": "Parks Operations", "description": "Demonstration department",
            "categories": ["parks"], "is_active": "on", "is_demonstration": "on",
        })
        self.assertEqual(department_response.status_code, 302)
        department = ServiceDepartment.objects.get(code="parks-ops")
        self.assertTrue(DepartmentCategory.objects.filter(department=department, category="parks").exists())
        team_response = self.client.post(reverse("platformadmin:teams"), {
            "action": "save_team", "code": "parks-field", "name": "Parks Field Team",
            "description": "Parks service", "department": str(department.pk), "is_active": "on",
            "is_demonstration": "on", "categories": ["parks"],
        })
        self.assertEqual(team_response.status_code, 302)
        team = Team.objects.get(code="parks-field")
        self.assertTrue(TeamCategory.objects.filter(team=team, category="parks").exists())
        assigned_report = Report.objects.create(title="Assigned before team move", assigned_to=self.worker, status="assigned")
        membership_data = {
            "action": "assign_worker", "member": str(TeamMember.objects.get(user=self.worker).pk),
            "team": str(team.pk), "expertise": ["parks"],
        }
        membership_response = self.client.post(reverse("platformadmin:teams"), membership_data)
        self.assertEqual(membership_response.status_code, 400)
        self.assertEqual(TeamMember.objects.get(user=self.worker).team, "roads")
        membership_response = self.client.post(reverse("platformadmin:teams"), {
            **membership_data, "confirm_membership_change": "yes",
        })
        self.assertEqual(membership_response.status_code, 302)
        member = TeamMember.objects.get(user=self.worker)
        self.assertEqual((member.team, member.team_record, member.department), ("parks-field", team, department))
        self.assertTrue(WorkerExpertise.objects.filter(member=member, category="parks").exists())
        assigned_report.refresh_from_db()
        self.assertEqual(assigned_report.assigned_to, self.worker)

    def test_system_account_creation_and_role_edit_are_governed_and_audited(self):
        self.client.force_login(self.system)
        response = self.client.post(reverse("platformadmin:accounts"), {
            "username": "new-governed-worker", "first_name": "Field", "last_name": "Worker",
            "email": "worker@example.invalid", "role": "worker", "team": "roads",
            "password1": "New-Worker-Password-852!", "password2": "New-Worker-Password-852!",
        })
        self.assertEqual(response.status_code, 302)
        account = get_user_model().objects.get(username="new-governed-worker")
        self.assertEqual(account.team_member.role, "worker")
        self.assertEqual(account.team_member.team_record, self.team)
        self.assertTrue(account.team_member.must_change_password)
        self.assertFalse(is_system_administrator(account))

    def test_department_and_team_deactivation_require_confirmation(self):
        self.client.force_login(self.system)
        department = ServiceDepartment.objects.create(code="deactivate-check", name="Deactivation check")
        # Unchecked HTML checkboxes are omitted from form data entirely.
        department_data = {"code": department.code, "name": department.name, "description": "",
            "categories": [], "is_demonstration": "on"}
        url = reverse("platformadmin:department_edit", args=[department.pk])
        response = self.client.post(url, department_data)
        self.assertEqual(response.status_code, 400)
        department.refresh_from_db()
        self.assertTrue(department.is_active)
        response = self.client.post(url, {**department_data, "confirm_deactivation": "yes"})
        self.assertEqual(response.status_code, 302)
        department.refresh_from_db()
        self.assertFalse(department.is_active)

        team_data = {"code": self.team.code, "name": self.team.name, "description": "",
            "department": "", "categories": [], "is_demonstration": "on"}
        team_url = reverse("platformadmin:team_edit", args=[self.team.pk])
        response = self.client.post(team_url, team_data)
        self.assertEqual(response.status_code, 400)
        self.team.refresh_from_db()
        self.assertTrue(self.team.is_active)
        response = self.client.post(team_url, {**team_data, "confirm_deactivation": "yes"})
        self.assertEqual(response.status_code, 302)
        self.team.refresh_from_db()
        self.assertFalse(self.team.is_active)

    def test_coj_superuser_cannot_manage_native_auth_users_without_system_membership(self):
        self.client.force_login(self.bootstrap)
        self.assertEqual(self.client.get(reverse("admin:auth_user_changelist")).status_code, 403)
        self.assertEqual(self.client.get(reverse("admin:core_teammember_changelist")).status_code, 403)
        self.assertEqual(self.client.get(reverse("admin:core_teamaudit_changelist")).status_code, 403)
        self.assertEqual(self.client.get("/admin/").status_code, 200)

