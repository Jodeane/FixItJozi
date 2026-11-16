"""Public map data, limited independently from the accessible report list."""
from django.urls import reverse
from django.utils import timezone
from .config import MIDRAND_CENTER, MIDRAND_BOUNDS
from .queries import filtered_reports, in_midrand


def pulse_data(params):
    issues = in_midrand(filtered_reports(params))
    located = issues.filter(latitude__range=(-90, 90), longitude__range=(-180, 180))
    features = [{"reference": issue.reference_number, "title": issue.title, "category": issue.issue_type,
        "category_label": str(issue.get_issue_type_display()), "status": issue.status,
        "status_label": str(issue.get_status_display()), "address": issue.address, "neighbourhood": issue.neighbourhood,
        "latitude": issue.latitude, "longitude": issue.longitude,
        "approximate": issue.location_accuracy == "area",
        "confirmed": bool(issue.status == "resolved" and issue.resident_confirmed),
        "url": reverse("report_detail", args=[issue.reference_number])} for issue in located[:500]]
    return {"reports": features, "total": issues.count(), "located_total": located.count(), "unlocated_total": issues.count() - located.count(),
        "open": issues.exclude(status="resolved").count(),
        "confirmed": issues.filter(status="resolved", resident_confirmed=True).count(),
        "truncated": located.count() > 500, "center": MIDRAND_CENTER, "bounds": MIDRAND_BOUNDS,
        "updated_at": timezone.now().isoformat()}
