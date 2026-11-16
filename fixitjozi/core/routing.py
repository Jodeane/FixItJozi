"""Department routing suggestions and explicit assignment validation."""
from dataclasses import dataclass

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from .models import DepartmentAssignmentAudit, DepartmentCategory, ServiceDepartment, TeamMember
from .roles import role_for


@dataclass(frozen=True)
class RoutingSuggestion:
    department: ServiceDepartment | None
    state: str
    alternatives: tuple[ServiceDepartment, ...] = ()


def suggest_department(report):
    candidates = tuple(ServiceDepartment.objects.filter(is_active=True,
        category_links__category=report.issue_type).distinct().order_by("name", "pk"))
    if not candidates:
        return RoutingSuggestion(None, "unresolved")
    if len(candidates) > 1:
        return RoutingSuggestion(None, "ambiguous", candidates)
    return RoutingSuggestion(candidates[0], "suggested", candidates)


@transaction.atomic
def assign_report_department(report, department, actor):
    if role_for(actor) != "admin":
        raise PermissionDenied("Only a COJ Administrator may route operational reports.")
    report = type(report).objects.select_for_update().get(pk=report.pk)
    department = ServiceDepartment.objects.select_for_update().get(pk=department.pk, is_active=True)
    if not DepartmentCategory.objects.filter(department=department, category=report.issue_type).exists():
        raise ValidationError("The selected department is not configured for this report category.")
    if report.assigned_to_id:
        member = TeamMember.objects.filter(user_id=report.assigned_to_id, role="worker", user__is_active=True).first()
        if member is None:
            raise ValidationError("The assigned worker is not currently eligible.")
        if member.department_id and member.department_id != department.pk:
            raise ValidationError("The assigned worker belongs to a different department.")
    previous_id = report.department_id
    if previous_id == department.pk:
        return report
    report.department = department
    report.save(update_fields=["department", "updated_at"])
    DepartmentAssignmentAudit.objects.create(report=report, actor=actor,
        previous_department_id=previous_id, department=department)
    return report
