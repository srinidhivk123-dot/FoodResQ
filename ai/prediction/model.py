"""Shared features and lightweight inference for the synthetic meals experiment."""

from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

ARTIFACT = Path(__file__).with_name("synthetic_v1.json")
VENUES = ("canteen", "restaurant", "event")


class Service(BaseModel):
    model_config = ConfigDict(extra="forbid")
    service_date: date
    venue: Literal["canteen", "restaurant", "event"]
    expected_guests: int = Field(strict=True, ge=30, le=500)
    prepared_meals: int = Field(strict=True, ge=30, le=625)

    @model_validator(mode="after")
    def check_range(self):
        if not self.expected_guests <= self.prepared_meals <= self.expected_guests * 1.25:
            raise ValueError("Model requires prepared_meals between 100% and 125% of expected_guests")
        return self


def segment(service: Service) -> str:
    day_type = "weekend" if service.service_date.weekday() >= 5 else "weekday"
    return f"{service.venue}_{day_type}"


class Metrics(BaseModel):
    mae_meals: float
    rmse_meals: float


class Model(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    version: Literal["synthetic-v1"]
    data_source: Literal["synthetic"]
    seed: int
    train_rows: int
    test_rows: int
    test_start: date
    intercepts: dict[str, float]
    coefficients: dict[str, float]
    evaluation: dict[str, Metrics]

    def estimate(self, service: Service) -> int:
        key = segment(service)
        consumed = self.intercepts[key] + self.coefficients[key] * service.expected_guests
        raw = service.prepared_meals - consumed
        return max(0, min(service.prepared_meals, round(raw)))


@lru_cache(maxsize=1)
def load_model() -> Model:
    return Model.model_validate_json(ARTIFACT.read_bytes())
