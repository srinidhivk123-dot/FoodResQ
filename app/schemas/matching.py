from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.matching.eligibility import Rejection
from app.schemas.donation import DonationResponse


class CriterionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    score: float = Field(ge=0, le=100)
    weight: float
    contribution: float
    reason: str


class RecommendationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ngo_id: int
    requirement_id: int
    score: float = Field(ge=0, le=100)
    distance_km: float
    pickup_minutes: float
    criteria: list[CriterionResponse]
    algorithm_version: str
    explanation: str


class RejectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ngo_id: int
    requirement_id: int | None
    reasons: list[Rejection]


class RankingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    recommendations: list[RecommendationResponse]
    rejected: list[RejectionResponse]


class MatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    requirement_id: int = Field(gt=0, strict=True)


class MatchResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    donation_id: int
    ngo_id: int
    requirement_id: int
    matched_by_id: int
    status: str
    quantity: float
    score: float
    distance_km: float
    score_breakdown: list[CriterionResponse]
    explanation: dict[str, str | float]
    algorithm_version: str
    created_at: datetime
    responded_at: datetime | None
    closed_at: datetime | None


class NgoMatchResponse(BaseModel):
    id: int
    donation_id: int
    requirement_id: int
    quantity: float
    status: str
    created_at: datetime
    responded_at: datetime | None
    closed_at: datetime | None
    donation: DonationResponse | None
