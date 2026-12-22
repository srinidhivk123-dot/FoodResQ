
from datetime import datetime, timezone
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator
)


FoodType = Literal["vegetarian", "non_vegetarian"]


def normalize_datetime(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class DonationCreate(BaseModel):
    title: str = Field(min_length=3, max_length=150)
    description: str | None = None

    quantity: float = Field(gt=0)
    unit: str = Field(min_length=1, max_length=30)

    food_type: FoodType

    prepared_at: datetime
    expires_at: datetime

    pickup_address: str = Field(min_length=5, max_length=255)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def validate_dates(self):
        self.prepared_at = normalize_datetime(self.prepared_at)
        self.expires_at = normalize_datetime(self.expires_at)

        if self.expires_at <= self.prepared_at:
            raise ValueError("Expiry time must be after preparation time")

        if self.expires_at <= datetime.now(timezone.utc):
            raise ValueError("Expiry time must be in the future")

        return self



class DonationUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=150)
    description: str | None = None
    quantity: float | None = Field(default=None, gt=0)
    unit: str | None = Field(default=None, min_length=1, max_length=30)
    food_type: FoodType | None = None
    prepared_at: datetime | None = None
    expires_at: datetime | None = None
    pickup_address: str | None = Field(default=None, min_length=5, max_length=255)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="before")
    @classmethod
    def reject_null_required_fields(cls, value):
        if isinstance(value, dict):
            required_fields = {
                "title",
                "quantity",
                "unit",
                "food_type",
                "prepared_at",
                "expires_at",
                "pickup_address"
            }

            for field in required_fields:
                if field in value and value[field] is None:
                    raise ValueError(
                        f"{field} cannot be null"
                    )

        return value

    @model_validator(mode="after")
    def validate_update(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")

        if self.prepared_at is not None:
            self.prepared_at = normalize_datetime(self.prepared_at)

        if self.expires_at is not None:
            self.expires_at = normalize_datetime(self.expires_at)

        return self



class DonationResponse(BaseModel):
    id: int
    donor_id: int
    title: str
    description: str | None
    quantity: float
    unit: str
    food_type: str
    prepared_at: datetime
    expires_at: datetime
    pickup_address: str
    latitude: float | None
    longitude: float | None
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TransitionRequest(BaseModel):
    new_status: Literal[
        "matched",
        "accepted",
        "assigned",
        "picked_up",
        "delivered",
        "cancelled",
        "expired"
    ]
    reason: str | None = Field(default=None, max_length=500)


class DonationAuditResponse(BaseModel):
    id: int
    donation_id: int
    previous_status: str | None
    new_status: str
    actor_id: int | None
    reason: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
