"""Locally attributed area/road reference points, never presented as house locations."""
from functools import lru_cache
import json
import re
from django.conf import settings


@lru_cache(maxsize=1)
def reference_places():
    path = settings.BASE_DIR / "core/static/data/midrand-roads.geojson"
    data = json.loads(path.read_text(encoding="utf-8"))
    places = []
    for feature in data["features"]:
        name = feature.get("properties", {}).get("name", "")
        geometry = feature.get("geometry", {})
        if not name:
            continue
        if geometry["type"] == "Point":
            point = geometry["coordinates"]
        elif geometry["type"] == "LineString":
            points = geometry["coordinates"]
            point = points[len(points) // 2]
        elif geometry["type"] == "MultiLineString":
            points = max(geometry["coordinates"], key=len)
            point = points[len(points) // 2]
        else:
            continue
        places.append({"label": name + ", Midrand", "name": name, "latitude": point[1], "longitude": point[0],
            "approximate": True, "source": "local reference", "point": geometry["type"] == "Point"})
    return places


def normalise(text):
    text = re.sub(r"[^a-z0-9 ]", " ", text.lower())
    aliases = {"st": "street", "rd": "road", "ave": "avenue", "dr": "drive", "cres": "crescent"}
    return " ".join(aliases.get(word, word) for word in text.split())


def area_location(neighbourhood, address=""):
    area = normalise(neighbourhood)
    address = normalise(address)
    for place in reference_places():
        name = normalise(place["name"])
        if place["point"] and (name == area or (name != "midrand" and re.search(r"\b" + re.escape(name) + r"\b", address))):
            return place["latitude"], place["longitude"]
    return None


def local_search(query):
    terms = [term for term in normalise(query).split() if not term.isdigit() and term not in {"midrand", "south", "africa"}]
    if not terms:
        return []
    # A street with a neighbourhood suffix should still match our local road
    # reference. Never turn a house number into a claimed house-level location.
    context = {"midrand", "south", "africa", "gauteng", "johannesburg"}
    from .config import NEIGHBOURHOODS
    for area, _ in NEIGHBOURHOODS:
        if normalise(area) in normalise(query):
            context.update(normalise(area).split())
    street_terms = [term for term in terms if term not in context]
    matches, seen = [], set()
    for place in reference_places():
        name = normalise(place["name"])
        if name in seen or not (all(term in name for term in terms) or
                street_terms and all(term in name for term in street_terms)):
            continue
        seen.add(name)
        matches.append({key: value for key, value in place.items() if key not in {"name", "point"}})
    return matches[:5]
