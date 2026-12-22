from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, PositiveInt


class ProfileInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    transport: str = Field(min_length=1, max_length=30)
    available: bool


class Profile(ProfileInput):
    model_config = ConfigDict(from_attributes=True)
    id: int


class AssignRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    volunteer_id: PositiveInt


class AssignmentView(BaseModel):
    donation_id: int
    volunteer_id: int
    status: str
    assigned_at: datetime
    title: str
    quantity: float
    unit: str
    expires_at: datetime
    pickup_address: str | None = None
    dropoff_latitude: float | None = None
    dropoff_longitude: float | None = None
