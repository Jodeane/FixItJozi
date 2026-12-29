"""Advisory matching using saved coordinates, never automatic merging."""
import math
from .queries import report_queryset


def nearby_reports(category, latitude=None, longitude=None, neighbourhood="", exclude="", radius=150):
    issues = report_queryset().filter(issue_type=category).exclude(status="resolved")
    if exclude:
        issues = issues.exclude(reference_number__iexact=exclude)
    if latitude is None or longitude is None:
        return [(issue, None) for issue in issues.filter(neighbourhood=neighbourhood)[:5]] if neighbourhood else []
    delta_lat = radius / 111_000
    delta_lon = radius / (111_000 * max(abs(math.cos(math.radians(latitude))), 0.01))
    candidates = issues.exclude(location_accuracy="area").filter(latitude__range=(latitude-delta_lat, latitude+delta_lat),
        longitude__range=(longitude-delta_lon, longitude+delta_lon))
    matches = []
    for issue in candidates:
        lat1, lat2 = math.radians(latitude), math.radians(issue.latitude)
        dlat, dlon = lat2-lat1, math.radians(issue.longitude-longitude)
        value = math.sin(dlat/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin(dlon/2)**2
        distance = 6_371_000 * 2 * math.asin(math.sqrt(min(1, max(0, value))))
        if distance <= radius:
            matches.append((issue, round(distance)))
    return sorted(matches, key=lambda match: (match[1], -match[0].pk))[:5]
