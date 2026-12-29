from django.core.management.base import BaseCommand
from django.db import transaction
from core.models import Report, ReportUpdate


class Command(BaseCommand):
    help = "Add six clearly labelled demonstration reports; safe to run more than once."

    @transaction.atomic
    def handle(self, *args, **options):
        examples = [
            ("JHBDEMO00001", "roads", "Pothole near the library", "logged", "Church Street, Halfway House, Midrand", -25.9992, 28.1263, "Halfway House"),
            ("JHBDEMO00002", "water", "Leaking water pipe", "assigned", "Le Roux Avenue, Vorna Valley, Midrand", -26.0091, 28.1124, "Vorna Valley"),
            ("JHBDEMO00003", "electricity", "Streetlight needs a repair", "in_progress", "Lever Road, Noordwyk, Midrand", -25.965, 28.122, "Noordwyk"),
            ("JHBDEMO00004", "waste", "Missed refuse collection", "resolved", "Seventh Road, Carlswald, Midrand", -25.976, 28.102, "Carlswald"),
            ("JHBDEMO00005", "parks", "Broken playground gate", "logged", "Rabie Ridge, Midrand", -26.031, 28.167, "Rabie Ridge"),
            ("JHBDEMO00006", "traffic", "Traffic signal out of order", "assigned", "Ivory Park, Midrand", -25.990, 28.198, "Ivory Park"),
        ]
        added = 0
        order = [key for key, label in Report.STATUS_CHOICES]
        for reference, category, title, status, address, lat, lon, neighbourhood in examples:
            report, created = Report.objects.get_or_create(reference_number=reference, defaults={
                "issue_type": category, "title": "[Demo] " + title, "status": status,
                "priority": "unreviewed", "address": address, "neighbourhood": neighbourhood, "latitude": lat, "longitude": lon,
                "description": "Demonstration report for testing FixIt Jozi. This is fictional sample data and has not been sent to a municipality."})
            if created:
                added += 1
                for step in order[:order.index(status)+1]:
                    ReportUpdate.objects.create(report=report, status=step, note="Demonstration status update for the student project.")
        self.stdout.write(self.style.SUCCESS(f"Added {added} demonstration reports. Existing reports were kept."))
