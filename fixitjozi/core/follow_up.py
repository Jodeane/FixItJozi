"""Internal follow-up targets; these are not municipal service-level promises."""
from dataclasses import dataclass
from datetime import timedelta

from django.utils import timezone

from .models import InternalFollowUpRule


@dataclass(frozen=True)
class FollowUpState:
    label: str
    due_at: object | None = None
    overdue: bool = False
    rule: InternalFollowUpRule | None = None


def follow_up_state(report, now=None):
    if report.status == "resolved":
        return FollowUpState("Resolved")
    now = now or timezone.now()
    rules = list(InternalFollowUpRule.objects.filter(is_active=True).filter(
        category__in=["", report.issue_type], priority__in=["", report.priority]))
    if not rules:
        return FollowUpState("Target not established")
    rules.sort(key=lambda rule: (bool(rule.category), bool(rule.priority)), reverse=True)
    rule = rules[0]
    due_at = report.created_at + timedelta(days=rule.follow_up_days)
    return FollowUpState("Internal follow-up overdue" if now > due_at else "Internal follow-up scheduled",
        due_at=due_at, overdue=now > due_at, rule=rule)
