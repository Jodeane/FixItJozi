"""Address ranking, reverse lookup and truthful fallbacks for selected pins."""
from datetime import timedelta
from io import BytesIO
import json
from unittest.mock import patch
from urllib.error import URLError
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from .geocoding import search_locations, reverse_location
from .locations import local_search
from .models import ServiceGate, Report
from .forms import ReportForm


def feature(label, lon=28.1263, lat=-25.9992, **properties):
    return {"geometry":{"coordinates":[lon,lat]}, "properties":{"name":label, "city":"Midrand", **properties}}


@override_settings(GEOCODER_ENABLED=True)
class LocationFlowTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client.force_login(get_user_model().objects.create_user("location-flow-fixture"))

    @patch("core.geocoding.urlopen")
    def test_house_number_ranking_and_neighbourhood_bias(self, provider):
        provider.return_value.__enter__.return_value = BytesIO(json.dumps({"features":[
            feature("Kite Street", street="Kite Street", osm_key="highway"),
            feature("", housenumber="703", street="Kite Street", suburb="Rabie Ridge"),
            feature("", housenumber="703", street="Unrelated Street", suburb="Rabie Ridge"),
            feature("", housenumber="702", street="Kite Street", suburb="Rabie Ridge")]}).encode())
        result = search_locations("703 Kite St", "Rabie Ridge")
        self.assertIn("703 Kite Street", result[0]["label"])
        self.assertFalse(result[0]["approximate"])
        self.assertTrue(next(item for item in result if item["label"].startswith("Kite Street"))["approximate"])
        self.assertIn("Rabie+Ridge", provider.call_args.args[0].full_url)

    def test_local_street_search_accepts_number_abbreviation_and_area_suffix(self):
        results = local_search("123 New Rd Halfway House Midrand")
        self.assertTrue(results)
        self.assertTrue(all(item["approximate"] for item in results))
        self.assertIn("New Road", results[0]["label"])

    @patch("core.geocoding.urlopen")
    def test_reverse_lookup_returns_nearby_label_and_caches_it(self, provider):
        provider.return_value.__enter__.return_value = BytesIO(json.dumps({"features":[
            feature("", housenumber="5", street="Main Road")]}).encode())
        result = reverse_location(-25.9992,28.1263)
        self.assertIn("Main Road", result["label"])
        self.assertEqual(reverse_location(-25.9992,28.1263),result)
        self.assertIn("/reverse?",provider.call_args.args[0].full_url)
        provider.assert_called_once()

    @patch("core.geocoding.urlopen")
    def test_reverse_lookup_does_not_offer_a_distant_street(self, provider):
        provider.return_value.__enter__.return_value = BytesIO(json.dumps({"features":[
            feature("Distant Street",lat=-26.05)]}).encode())
        self.assertIsNone(reverse_location(-25.9992,28.1263))

    def test_reverse_api_authentication_validation_and_shared_throttle(self):
        url=reverse("api_location_address")
        for values in ({},{"latitude":"nan","longitude":"28"},{"latitude":"-33","longitude":"18"}):
            self.assertEqual(self.client.get(url,values).status_code,400)
        ServiceGate.objects.create(name="geocoding",next_allowed_at=timezone.now()+timedelta(seconds=10))
        self.assertEqual(self.client.get(url,{"latitude":-25.9992,"longitude":28.1263}).status_code,429)
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code,401)

    @override_settings(GEOCODER_ENABLED=False)
    def test_disabled_provider_keeps_pin_without_inventing_a_street(self):
        result=self.client.get(reverse("api_location_address"),{"latitude":-25.9992,"longitude":28.1263})
        self.assertEqual(result.status_code,200)
        self.assertIsNone(result.json()["result"])

    @patch("core.geocoding.urlopen",side_effect=URLError("offline"))
    def test_reverse_provider_failure_is_recoverable(self, provider):
        self.assertEqual(self.client.get(reverse("api_location_address"),
            {"latitude":-25.9992,"longitude":28.1263}).status_code,503)

    def test_all_categories_have_guidance_in_public_offline_shell(self):
        self.assertEqual(set(ReportForm().category_guidance),set(dict(Report.ISSUE_TYPES)))
        self.client.logout()
        response=self.client.get(reverse("offline_report"))
        self.assertContains(response,'id="category-guidance-data"')
        self.assertContains(response,"Tell us about the water problem.")
