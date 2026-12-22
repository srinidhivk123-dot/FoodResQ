from typing import Annotated

from pydantic import PositiveFloat, StringConstraints

from app.schemas.donation import FoodType
from app.schemas.ngo_common import NgoInput, NgoPatch, NgoRecord


Unit = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_lower=True, min_length=1, max_length=30),
]


class NgoRequirementCreate(NgoInput):
    food_type: FoodType
    required_quantity: PositiveFloat
    max_capacity: PositiveFloat
    unit: Unit
    is_active: bool = True


class NgoRequirementUpdate(NgoPatch):
    food_type: FoodType | None = None
    required_quantity: PositiveFloat | None = None
    max_capacity: PositiveFloat | None = None
    unit: Unit | None = None
    is_active: bool | None = None


class NgoRequirementResponse(NgoRequirementCreate, NgoRecord):
    pass
