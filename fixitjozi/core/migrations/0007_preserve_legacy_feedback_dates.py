from django.db import migrations
from django.db.models import F


def preserve_dates(apps, schema_editor):
    # Adding auto_now initially populates old rows with migration time. The
    # original saved date is the only recorded evidence for legacy feedback.
    feedback = apps.get_model("core", "ResolutionFeedback")
    feedback.objects.filter(resolution_version=0).update(updated_at=F("created_at"))


class Migration(migrations.Migration):
    dependencies = [("core", "0006_report_resolution_version_report_resolved_at_and_more")]
    operations = [migrations.RunPython(preserve_dates, migrations.RunPython.noop)]
