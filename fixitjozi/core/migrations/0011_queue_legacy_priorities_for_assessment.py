from django.db import migrations
from django.utils import timezone


def queue_legacy_priorities(apps, schema_editor):
    Report = apps.get_model("core", "Report")
    ReportUpdate = apps.get_model("core", "ReportUpdate")
    now = timezone.now()
    for report in Report.objects.filter(priority_assessed_at__isnull=True).exclude(status="resolved").exclude(priority="unreviewed").iterator():
        ReportUpdate.objects.create(report=report, status=report.status, kind="priority", priority=report.priority,
            resolution_version=report.resolution_version,
            note=f"Previous priority: {report.priority.title()}. This open report is now awaiting administrator assessment; its earlier priority is preserved here.")
        Report.objects.filter(pk=report.pk).update(priority="unreviewed", updated_at=now)


class Migration(migrations.Migration):
    dependencies = [("core", "0010_report_priority_assessed_at_and_more")]
    operations = [migrations.RunPython(queue_legacy_priorities, migrations.RunPython.noop)]
