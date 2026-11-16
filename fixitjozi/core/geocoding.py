"""Cached, rate-limited address suggestions with an attributed local fallback."""
from datetime import timedelta
import hashlib
import json
import math
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.parse import urlsplit, urlunsplit

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from .config import MIDRAND_BOUNDS, MIDRAND_CENTER
from .models import ServiceGate
from .locations import local_search, normalise, area_location


class GeocodingError(Exception):
    pass


class GeocodingBusy(GeocodingError):
    pass


def reserve_provider():
    now = timezone.now()
    ServiceGate.objects.get_or_create(name="geocoding", defaults={"next_allowed_at": now})
    return ServiceGate.objects.filter(name="geocoding", next_allowed_at__lte=now).update(
        next_allowed_at=now + timedelta(seconds=settings.GEOCODER_INTERVAL_SECONDS))


def provider_results(payload):
    results = []
    for feature in payload.get("features", []):
        coordinates = feature.get("geometry", {}).get("coordinates", [])
        properties = feature.get("properties", {})
        if len(coordinates) != 2:
            continue
        try:
            lon, lat = map(float, coordinates)
        except (TypeError, ValueError):
            continue
        west, south, east, north = MIDRAND_BOUNDS
        if not (math.isfinite(lat) and math.isfinite(lon) and south <= lat <= north and west <= lon <= east):
            continue
        street = " ".join(str(properties[key]) for key in ("housenumber", "street") if properties.get(key))
        parts = [properties.get("name"), street, properties.get("suburb") or properties.get("district"),
            properties.get("city"), properties.get("postcode")]
        label = ", ".join(dict.fromkeys(str(part) for part in parts if part))[:255]
        if label:
            approximate = not properties.get("housenumber") and (properties.get("osm_key") in {"highway", "place"}
                or bool(properties.get("street") and not properties.get("name")))
            results.append({"label": label, "latitude": lat, "longitude": lon,
                "approximate": approximate, "source": "Photon", "house_number": str(properties.get("housenumber", ""))})
    return results


def search_locations(query, neighbourhood=""):
    query = " ".join(query.split())
    key = "geocode:v2:" + hashlib.sha256((query.casefold() + "|" + neighbourhood).encode()).hexdigest()
    cached = cache.get(key)
    if cached is not None:
        return cached
    if not settings.GEOCODER_ENABLED:
        return local_search(query)
    if not reserve_provider():
        local = local_search(query)
        if local:
            return local
        raise GeocodingBusy("Address search is busy. Please try again shortly.")
    focus = area_location(neighbourhood) or MIDRAND_CENTER
    context = ", " + neighbourhood if neighbourhood and normalise(neighbourhood) not in normalise(query) else ""
    params = {"q": query + context + ("" if "midrand" in query.lower() else ", Midrand, South Africa"),
        "limit": 10, "lat": focus[0], "lon": focus[1], "zoom": 13,
        "bbox": ",".join(str(value) for value in MIDRAND_BOUNDS), "lang": "en"}
    request = Request(settings.GEOCODER_URL + "?" + urlencode(params),
        headers={"User-Agent": settings.GEOCODER_USER_AGENT, "Accept": "application/json"})
    try:
        with urlopen(request, timeout=5) as response:
            payload = json.load(response)
        results = provider_results(payload)
        terms = set(normalise(query).split())
        numbers = {term for term in terms if term.isdigit()}
        street_terms = terms - numbers - {"street", "road", "avenue", "drive", "crescent", "midrand", "south", "africa", "gauteng"}
        if neighbourhood:
            street_terms -= set(normalise(neighbourhood).split())
        def score(item):
            words = set(normalise(item["label"]).split())
            return (len(street_terms & words), bool(numbers and item["house_number"] in numbers), len(terms & words),
                bool(neighbourhood and normalise(neighbourhood) in normalise(item["label"])), not item["approximate"])
        results.sort(key=score, reverse=True)
        results = list({(item["label"], item["latitude"], item["longitude"]): item for item in results}.values())[:5]
        if not results:
            results = local_search(query)
        cache.set(key, results, 3600)
        return results
    except (HTTPError, URLError, TimeoutError, ValueError, TypeError, AttributeError) as exc:
        local = local_search(query)
        if local:
            return local
        raise GeocodingError("Address search is unavailable. You can still type an address or use your location.") from exc


def reverse_location(latitude, longitude):
    """Return a nearby label without relocating the resident's selected pin."""
    key = f"geocode:reverse:{latitude:.5f}:{longitude:.5f}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    if not settings.GEOCODER_ENABLED:
        return None
    if not reserve_provider():
        raise GeocodingBusy("Address lookup is busy. The selected pin is kept.")
    url = urlsplit(settings.GEOCODER_URL)
    endpoint = urlunsplit((url.scheme, url.netloc, url.path.rstrip('/').removesuffix('/api') + '/reverse', '', ''))
    params = urlencode({"lat": latitude, "lon": longitude, "radius": .2, "limit": 3, "lang": "en"})
    request = Request(endpoint + "?" + params,
        headers={"User-Agent": settings.GEOCODER_USER_AGENT, "Accept": "application/json"})
    try:
        with urlopen(request, timeout=5) as response:
            results = provider_results(json.load(response))
        def distance(item):
            return math.hypot((item["latitude"] - latitude) * 111_320,
                (item["longitude"] - longitude) * 111_320 * math.cos(math.radians(latitude)))
        results = [item for item in results if distance(item) <= 200]
        result = min(results, key=distance) if results else None
        cache.set(key, result or {}, 3600)
        return result
    except (HTTPError, URLError, TimeoutError, ValueError, TypeError, AttributeError) as exc:
        raise GeocodingError("A nearby address could not be found. The selected pin is kept.") from exc
