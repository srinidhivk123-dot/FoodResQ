from math import asin, cos, radians, sin, sqrt

from app.matching.types import Location


EARTH_RADIUS_KM = 6371.0088


def haversine_km(start: Location, end: Location) -> float:
    """Great-circle distance, independent of road layout and traffic."""
    lat1, lat2 = radians(start.latitude), radians(end.latitude)
    delta_lon = radians(end.longitude - start.longitude)
    a = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin(delta_lon / 2) ** 2
    return 2 * EARTH_RADIUS_KM * asin(sqrt(min(1.0, max(0.0, a))))
