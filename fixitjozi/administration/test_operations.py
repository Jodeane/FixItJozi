from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from core.models import DepartmentAssignmentAudit, DepartmentCategory, PlatformAdministrator, Report, ServiceDepartment


class AdministratorOperationsTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_user("operations-admin", is_staff=True)
        self.report = Report.objects.create(title="Unassigned road report", issue_type="roads")
        self.department = ServiceDepartment.objects.create(code="roads-demo", name="Roads demonstration")
        DepartmentCategory.objects.create(department=self.department, category="roads")

    def test_operational_configuration_screens_are_restricted_to_coj_administrators(self):
        for name in ("departments", "geography", "follow_ups", "handoffs"):
            self.assertEqual(self.client.get(reverse(f"administration:{name}")).status_code, 302)
        self.client.force_login(self.admin)
        for name in ("departments", "geography", "follow_ups", "handoffs"):
            self.assertEqual(self.client.get(reverse(f"administration:{name}")).status_code, 200)
        technical = get_user_model().objects.create_user("technical-only")
        PlatformAdministrator.objects.create(user=technical, granted_by=self.admin)
        self.client.force_login(technical)
        for name in ("departments", "geography", "follow_ups", "handoffs"):
            self.assertEqual(self.client.get(reverse(f"administration:{name}")).status_code, 403)

    def test_department_route_is_validated_and_audited(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("administration:report_department", args=[self.report.reference_number]), {
            "department": self.department.pk,
            "next": reverse("administration:dashboard"),
        })
        self.assertEqual(response.status_code, 302)
        self.report.refresh_from_db()
        self.assertEqual(self.report.department, self.department)
        event = DepartmentAssignmentAudit.objects.get(report=self.report)
        self.assertEqual((event.actor, event.department), (self.admin, self.department))

    def test_handoff_records_are_manual_and_audited(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("administration:handoffs"), {
            "report": self.report.pk,
            "organization_label": "Demonstration utility",
            "external_reference": "DEMO-1",
            "status": "sent",
            "note": "Manual demonstration record",
        })
        self.assertEqual(response.status_code, 302)
        self.assertContains(self.client.get(reverse("administration:handoffs")), "DEMO-1")

