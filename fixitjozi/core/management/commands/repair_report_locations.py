"""Repair missing legacy pins using address search, then labelled area references."""
import time
from django.core.management.base import BaseCommand
from core.geocoding import search_locations, GeocodingError
from core.locations import area_location
from core.models import Report


class Command(BaseCommand):
    help = "Resolve missing map locations; uncertain addresses stay in the unlocated list."

    def add_arguments(self, parser):
        parser.add_argument("--online", action="store_true", help="Try Photon before using a known neighbourhood centre.")

    def handle(self, *args, **options):
        fixed = 0
        for report in Report.objects.filter(latitude__isnull=True):
            point = None
            if options["online"] and report.address:
                try:
                    results = search_locations(report.address)
                    # Legacy positions are estimates until the reporting resident checks them.
                    if results:
                        point = results[0]["latitude"], results[0]["longitude"]
                except GeocodingError:
                    pass
                time.sleep(1.2)
            point = point or area_location(report.neighbourhood, report.address)
            if point:
                report.latitude, report.longitude = point
                report.location_accuracy = "area"
                report.save(update_fields=["latitude", "longitude", "location_accuracy"])
                fixed += 1
        self.stdout.write(f"Added {fixed} approximate pins. {Report.objects.filter(latitude__isnull=True).count()} reports still need a location correction.")
