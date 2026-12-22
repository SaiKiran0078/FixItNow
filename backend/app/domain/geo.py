"""Distance helpers (pure)."""
from __future__ import annotations

from math import asin, cos, radians, sin, sqrt


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    d_lat, d_lng = radians(lat2 - lat1), radians(lng2 - lng1)
    h = sin(d_lat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(d_lng / 2) ** 2
    return 2 * 6371 * asin(sqrt(h))


def bounding_box(lat: float, lng: float, radius_km: float) -> tuple[float, float, float, float]:
    """(min_lat, max_lat, min_lng, max_lng) that contains every point within radius_km. Used to narrow the SQL query
    before the exact distance is computed. Near the poles or the date line it falls back to the full range."""
    d_lat = radius_km / 111.0
    cos_lat = cos(radians(lat))
    if cos_lat < 0.01 or abs(lat) + d_lat >= 89.9:
        return -90.0, 90.0, -180.0, 180.0
    d_lng = radius_km / (111.0 * cos_lat)
    if d_lng >= 180 or lng - d_lng < -180 or lng + d_lng > 180:
        return lat - d_lat, lat + d_lat, -180.0, 180.0
    return lat - d_lat, lat + d_lat, lng - d_lng, lng + d_lng
