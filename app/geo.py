"""GeoJSON helpers for Plotly/d3.

geoBoundaries rings are not consistently wound. Leaflet ignores winding, but
d3-geo (used by Plotly) treats a clockwise exterior ring as the whole sphere,
which makes the map look like one giant polygon. Rewind to the winding d3
expects: clockwise exterior, counter-clockwise holes.
"""
from __future__ import annotations

import copy


def _signed_area(ring: list) -> float:
    total = 0.0
    for i in range(len(ring) - 1):
        x1, y1 = ring[i][0], ring[i][1]
        x2, y2 = ring[i + 1][0], ring[i + 1][1]
        total += x1 * y2 - x2 * y1
    return total / 2.0


def _orient(ring: list, clockwise: bool) -> list:
    ring = [list(point) for point in ring]
    is_clockwise = _signed_area(ring) < 0
    if is_clockwise == clockwise:
        return ring
    return list(reversed(ring))


def _rewind_polygon(polygon: list) -> list:
    if not polygon:
        return polygon
    rings = [_orient(polygon[0], clockwise=True)]
    rings.extend(_orient(ring, clockwise=False) for ring in polygon[1:])
    return rings


def rewind_feature_collection(geo: dict) -> dict:
    """Return a copy with d3-compatible ring winding and a stable string id."""
    out = copy.deepcopy(geo)
    for feature in out.get("features", []):
        props = feature.get("properties") or {}
        if props.get("state") and props.get("district"):
            feature["id"] = f"{props['state']}|{props['district']}"
        geometry = feature.get("geometry")
        if not geometry:
            continue
        if geometry.get("type") == "Polygon":
            geometry["coordinates"] = _rewind_polygon(geometry.get("coordinates") or [])
        elif geometry.get("type") == "MultiPolygon":
            geometry["coordinates"] = [
                _rewind_polygon(polygon)
                for polygon in (geometry.get("coordinates") or [])
            ]
    return out
