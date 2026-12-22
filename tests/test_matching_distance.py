import pytest
from pydantic import ValidationError

from app.matching.distance import haversine_km
from app.matching.types import Location


@pytest.mark.parametrize("start,end,km", [
    ((10, 76), (10, 76), 0),
    ((0, 0), (0, 1), 111.195),
    ((0, 179), (0, -179), 222.39),
    ((0, 0), (0, 180), 20015.114),
    ((60, 0), (60, 1), 55.597),
])
def test_distance(start, end, km):
    a = Location(latitude=start[0], longitude=start[1])
    b = Location(latitude=end[0], longitude=end[1])
    assert haversine_km(a, b) == pytest.approx(km, abs=0.001)
    assert haversine_km(b, a) == pytest.approx(km, abs=0.001)


@pytest.mark.parametrize("lat,lon", [(91, 0), (0, -181), (float("nan"), 0)])
def test_invalid_coordinates(lat, lon):
    with pytest.raises(ValidationError):
        Location(latitude=lat, longitude=lon)
