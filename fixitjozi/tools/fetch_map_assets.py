"""Manually refresh local map dependencies and a bounded OSM data snapshot.

Run only when maintaining assets; the application never queries Overpass at runtime.
This downloads raw vector data, not an archive of OSM raster tiles.
"""
import json
import sys
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

STATIC = Path(__file__).resolve().parents[1] / "core" / "static"
HEADERS = {"User-Agent": "FixItJozi/1.0 (local Midrand map asset preparation)"}


def compact_features(features):
    groups, points = {}, []
    for feature in features:
        if feature["geometry"]["type"] != "LineString":
            points.append(feature)
            continue
        props = feature["properties"]
        key = (props.get("name"), props.get("highway"), props.get("railway"))
        if key not in groups:
            groups[key] = {"type": "Feature", "properties": {**props, "osm_ids": []},
                "geometry": {"type": "MultiLineString", "coordinates": []}}
            groups[key]["properties"].pop("osm_id", None)
        groups[key]["properties"]["osm_ids"].append(props.get("osm_id"))
        groups[key]["geometry"]["coordinates"].append(feature["geometry"]["coordinates"])
    return [*groups.values(), *points]


def download(url):
    with urlopen(Request(url, headers=HEADERS), timeout=60) as response:
        return response.read()


def main():
    if "--compact-local" in sys.argv:
        destination = STATIC / "data" / "midrand-roads.geojson"
        data = json.loads(destination.read_text(encoding="utf-8"))
        data["features"] = compact_features(data["features"])
        destination.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f'Compacted reference map to {len(data["features"])} features, retaining source road segments.')
        return
    vendor = STATIC / "vendor" / "leaflet"
    vendor.mkdir(parents=True, exist_ok=True)
    for asset in ["leaflet.js", "leaflet.css", "images/layers.png", "images/layers-2x.png", "images/marker-icon.png", "images/marker-icon-2x.png", "images/marker-shadow.png"]:
        destination = vendor / asset
        destination.parent.mkdir(parents=True, exist_ok=True)
        content = download("https://unpkg.com/leaflet@1.9.4/dist/" + asset)
        if asset == "leaflet.js":
            content = content.replace(b"//# sourceMappingURL=leaflet.js.map", b"")
        destination.write_bytes(content)
    (vendor / "LICENSE").write_bytes(download("https://raw.githubusercontent.com/Leaflet/Leaflet/v1.9.4/LICENSE"))
    query = '''[out:json][timeout:30][maxsize:67108864];
    (way["highway"~"^(motorway|trunk|primary|secondary|tertiary)(_link)?$"](-26.12,27.95,-25.85,28.30);
     way["railway"="rail"](-26.12,27.95,-25.85,28.30););out tags geom;
    nwr["place"~"^(suburb|neighbourhood|quarter|town)$"]["name"](-26.12,27.95,-25.85,28.30);out tags center;'''
    request = Request("https://overpass-api.de/api/interpreter", data=urlencode({"data": query}).encode(), headers=HEADERS)
    with urlopen(request, timeout=60) as response:
        raw = json.load(response)
    features = []
    for item in raw["elements"]:
        tags = item.get("tags", {})
        properties = {key: tags[key] for key in ("name", "highway", "railway", "place") if key in tags}
        properties["osm_id"] = f'{item["type"]}/{item["id"]}'
        if "geometry" in item:
            coordinates = [[round(point["lon"], 5), round(point["lat"], 5)] for point in item["geometry"] if point]
            if len(coordinates) < 2:
                continue
            geometry = {"type": "LineString", "coordinates": coordinates}
        else:
            point = item.get("center", item)
            if "lat" not in point or "lon" not in point:
                continue
            geometry = {"type": "Point", "coordinates": [point["lon"], point["lat"]]}
        features.append({"type": "Feature", "properties": properties, "geometry": geometry})
    data = {"type": "FeatureCollection", "attribution": "© OpenStreetMap contributors", "license": "https://opendatacommons.org/licenses/odbl/1-0/",
        "source": "https://overpass-api.de/api/interpreter", "source_timestamp": raw.get("osm3s", {}).get("timestamp_osm_base"),
        "description": "Principal roads, railway and named places in the Midrand viewport. A reference map, not navigation data.",
        "features": compact_features(features)}
    destination = STATIC / "data" / "midrand-roads.geojson"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Saved Leaflet 1.9.4 and {len(features)} attributed map features ({destination.stat().st_size:,} bytes).")


if __name__ == "__main__":
    main()
