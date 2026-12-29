"""Allowlisted append helpers for privileged platform audit events."""
from core.models import PlatformAuditEvent


def record_platform_audit(*, actor, category, action, outcome, resource_type, summary,
    subject=None, resource_ref=""):
    allowed_categories = {value for value, _label in PlatformAuditEvent.CATEGORIES}
    allowed_outcomes = {value for value, _label in PlatformAuditEvent.OUTCOMES}
    if category not in allowed_categories or outcome not in allowed_outcomes:
        raise ValueError("Unsupported platform audit category or outcome.")
    # Deliberately accept no free-form details, request data, URLs, or report content.
    return PlatformAuditEvent.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        subject=subject,
        category=category,
        action=action[:40],
        outcome=outcome,
        resource_type=resource_type[:40],
        resource_ref=resource_ref[:80],
        summary=summary[:240],
    )
