from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.utils import timezone

from .follow_up import follow_up_state
from .geography import classify_coordinates, classify_report_area
from .models import (DepartmentAssignmentAudit, DepartmentCategory, GeographicArea, InternalFollowUpRule,
    Report, ServiceDepartment, TeamMember)
from .routing import assign_report_department, suggest_department


class RoutingGeographyAndFollowUpTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_user("extension-coj-admin", is_staff=True)
        TeamMember.objects.create(user=self.admin, role="admin")
        self.worker = User.objects.create_user("extension-worker")
        TeamMember.objects.create(user=self.worker, role="worker")
        self.other = User.objects.create_user("extension-resident")
        self.report = Report.objects.create(title="Road issue", issue_type="roads", status="assigned",
            assigned_to=self.worker, latitude=-25.5, longitude=28.5)

    def test_department_suggestion_requires_one_configured_responsibility(self):
        first = ServiceDepartment.objects.create(code="roads-demo", name="Roads demonstration")
        DepartmentCategory.objects.create(department=first, category="roads")
        suggestion = suggest_department(self.report)
        self.assertEqual((suggestion.state, suggestion.department), ("suggested", first))
        second = ServiceDepartment.objects.create(code="other-roads-demo", name="Other roads demonstration")
        DepartmentCategory.objects.create(department=second, category="roads")
        self.assertEqual(suggest_department(self.report).state, "ambiguous")

    def test_department_assignment_validates_scope_and_retains_history(self):
        department = ServiceDepartment.objects.create(code="roads-routing", name="Roads routing")
        DepartmentCategory.objects.create(department=department, category="roads")
        assigned = assign_report_department(self.report, department, self.admin)
        self.assertEqual(assigned.department, department)
        self.assertEqual(DepartmentAssignmentAudit.objects.get().actor, self.admin)
        with self.assertRaises(PermissionDenied):
            assign_report_department(self.report, department, self.other)
        ineligible = ServiceDepartment.objects.create(code="water-routing", name="Water routing")
        DepartmentCategory.objects.create(department=ineligible, category="water")
        with self.assertRaises(ValidationError):
            assign_report_department(self.report, ineligible, self.admin)

    def test_geographic_classification_reports_unknown_ambiguous_and_provisional_states(self):
        polygon = {"type": "Polygon", "coordinates": [[[28, -26], [29, -26], [29, -25], [28, -25], [28, -26]]]}
        area = GeographicArea.objects.create(name="Synthetic area", area_type="local_area", boundary_geojson=polygon)
        match = classify_coordinates(-25.5, 28.5)
        self.assertEqual((match.state, match.method, match.areas), ("classified", "provisional", (area,)))
        self.assertEqual(classify_coordinates(-25.5, 29.5).state, "unknown")
        overlap = GeographicArea.objects.create(name="Second synthetic area", area_type="extension", boundary_geojson=polygon)
        self.assertEqual(len(classify_coordinates(-25.5, 28.5).areas), 2)
        self.assertEqual(classify_coordinates(-25.5, 28.5).state, "ambiguous")
        with self.assertRaises(ValidationError):
            classify_report_area(self.report, area, self.admin, method="coordinate")
        classification = classify_report_area(self.report, area, self.admin, method="provisional")
        self.assertEqual(classification.method, "provisional")
        self.assertIsNotNone(overlap.pk)

    def test_verified_coordinate_classification_requires_a_single_verified_boundary(self):
        area = GeographicArea.objects.create(name="Verified area", area_type="ward", is_demonstration=False,
            boundary_verified=True, boundary_geojson={"type": "Polygon", "coordinates": [[[28, -26], [29, -26], [29, -25], [28, -25], [28, -26]]]})
        result = classify_report_area(self.report, area, self.admin, method="coordinate")
        self.assertEqual(result.method, "coordinate")

    def test_internal_follow_up_target_boundaries_and_missing_target(self):
        now = timezone.now()
        self.assertEqual(follow_up_state(self.report, now).label, "Target not established")
        rule = InternalFollowUpRule.objects.create(category="roads", priority="unreviewed", follow_up_days=3)
        self.report.created_at = now - timedelta(days=3)
        state = follow_up_state(self.report, now)
        self.assertEqual(state.label, "Internal follow-up scheduled")
        self.assertFalse(state.overdue)
        state = follow_up_state(self.report, now + timedelta(seconds=1))
        self.assertTrue(state.overdue)
        self.assertEqual(state.rule, rule)
        self.report.status = "resolved"
        self.assertEqual(follow_up_state(self.report, now + timedelta(days=30)).label, "Resolved")
