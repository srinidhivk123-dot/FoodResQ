from typing import Annotated

from pydantic import Field, NonNegativeInt, PositiveFloat

from app.schemas.ngo_common import NgoInput, NgoPatch, NgoRecord


Latitude = Annotated[float, Field(ge=-90, le=90)]
Longitude = Annotated[float, Field(ge=-180, le=180)]


class NgoProfileCreate(NgoInput):
    latitude: Latitude
    longitude: Longitude
    max_pickup_distance_km: PositiveFloat
    pickup_preparation_minutes: NonNegativeInt
    is_accepting_donations: bool = False


class NgoProfileUpdate(NgoPatch):
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    max_pickup_distance_km: PositiveFloat | None = None
    pickup_preparation_minutes: NonNegativeInt | None = None
    is_accepting_donations: bool | None = None


class NgoProfileResponse(NgoProfileCreate, NgoRecord):
    pass
