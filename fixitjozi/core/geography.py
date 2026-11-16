"""Provisional-safe geographic classification from configured GeoJSON polygons."""
from dataclasses import dataclass

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from .models import GeographicArea, ReportAreaClassification
from .roles import role_for


@dataclass(frozen=True)
class GeographicMatch:
    state: str
    areas: tuple[GeographicArea, ...] = ()
    method: str = "unknown"


def _point_in_ring(longitude, latitude, ring):
    inside = False
    if not isinstance(ring, list) or len(ring) < 4:
        return False
    previous = ring[-1]
    for current in ring:
        if not (isinstance(current, (list, tuple)) and len(current) >= 2
            and isinstance(previous, (list, tuple)) and len(previous) >= 2
            and all(isinstance(value, (int, float)) for value in (*current[:2], *previous[:2]))):
            return False
        x1, y1 = previous[0], previous[1]
        x2, y2 = current[0], current[1]
        if (y1 > latitude) != (y2 > latitude):
            crossing = (x2 - x1) * (latitude - y1) / ((y2 - y1) or 1e-30) + x1
            if longitude < crossing:
                inside = not inside
        previous = current
    return inside


def _point_in_polygon(longitude, latitude, rings):
    if not rings or not _point_in_ring(longitude, latitude, rings[0]):
        return False
    return not any(_point_in_ring(longitude, latitude, hole) for hole in rings[1:])


def _contains(geojson, longitude, latitude):
    if not isinstance(geojson, dict):
        return False
    kind = geojson.get("type")
    coordinates = geojson.get("coordinates")
    if kind == "Feature":
        return _contains(geojson.get("geometry"), longitude, latitude)
    if kind == "Polygon":
        return _point_in_polygon(longitude, latitude, coordinates)
    if kind == "MultiPolygon" and isinstance(coordinates, list):
        return any(_point_in_polygon(longitude, latitude, polygon) for polygon in coordinates)
    return False


def classify_coordinates(latitude, longitude):
    if not isinstance(latitude, (int, float)) or not isinstance(longitude, (int, float)):
        return GeographicMatch("unknown")
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        return GeographicMatch("unknown")
    candidates = tuple(area for area in GeographicArea.objects.filter(is_active=True,
        boundary_geojson__isnull=False).order_by("area_type", "name", "pk")
        if _contains(area.boundary_geojson, longitude, latitude))
    if len(candidates) > 1:
        return GeographicMatch("ambiguous", candidates, "manual-review")
    if not candidates:
        return GeographicMatch("unknown")
    area = candidates[0]
    method = "coordinate" if area.boundary_verified and not area.is_demonstration else "provisional"
    return GeographicMatch("classified", candidates, method)


@transaction.atomic
def classify_report_area(report, area, actor, method="manual"):
    if role_for(actor) != "admin":
        raise PermissionDenied("Only a COJ Administrator may classify report geography.")
    if not area.is_active:
        raise ValidationError("Inactive geographic areas cannot be assigned to reports.")
    if method == "coordinate":
        match = classify_coordinates(report.latitude, report.longitude)
        if match.state != "classified" or match.areas[0].pk != area.pk or match.method != "coordinate":
            raise ValidationError("The report does not fall within one verified, non-demonstration boundary.")
    elif method == "provisional":
        if not area.is_demonstration:
            raise ValidationError("Provisional classification is reserved for demonstration areas.")
    elif method != "manual":
        raise ValidationError("Choose manual, provisional or verified-coordinate classification.")
    classification, _ = ReportAreaClassification.objects.update_or_create(
        report=report, area=area, defaults={"method": method, "classified_by": actor})
    return classification
