from datetime import datetime
from typing import Annotated

from pydantic import (
    BaseModel, ConfigDict, Field, NonNegativeFloat, NonNegativeInt,
    PositiveFloat, StringConstraints,
)

from app.schemas.donation import FoodType


class MatchingInput(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)


class Location(MatchingInput):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class Food(MatchingInput):
    food_type: FoodType
    unit: Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=1)]


class DonationInput(Food):
    donation_id: int
    status: str
    quantity: PositiveFloat
    expires_at: datetime
    pickup: Location | None


class ProfileInput(MatchingInput):
    location: Location
    max_pickup_distance_km: PositiveFloat
    pickup_preparation_minutes: NonNegativeInt
    is_accepting_donations: bool


class RequirementInput(Food):
    requirement_id: int
    is_active: bool
    required_quantity: PositiveFloat
    max_capacity: PositiveFloat
    reserved_quantity: NonNegativeFloat = 0


class CandidateInput(MatchingInput):
    ngo_id: int
    role: str
    is_active: bool
    is_verified: bool
    profile: ProfileInput | None
    requirement: RequirementInput | None
