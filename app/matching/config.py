from math import isfinite
from typing import Self

from pydantic import BaseModel, ConfigDict, NonNegativeFloat, PositiveFloat, model_validator


ALGORITHM_VERSION = "weighted-v1"


class MatchingWeights(BaseModel):
    model_config = ConfigDict(frozen=True, allow_inf_nan=False, extra="forbid")

    distance: NonNegativeFloat = 30
    food: NonNegativeFloat = 15
    quantity: NonNegativeFloat = 25
    capacity: NonNegativeFloat = 15
    expiry: NonNegativeFloat = 15

    @model_validator(mode="after")
    def validate_total(self) -> Self:
        total = sum(self.model_dump().values())
        if not isfinite(total) or total <= 0:
            raise ValueError("Total weight must be finite and positive")
        return self


class MatchingConfig(BaseModel):
    model_config = ConfigDict(frozen=True, allow_inf_nan=False, extra="forbid")

    travel_speed_kmh: PositiveFloat = 25
    safety_buffer_minutes: NonNegativeFloat = 10
    weights: MatchingWeights = MatchingWeights()
