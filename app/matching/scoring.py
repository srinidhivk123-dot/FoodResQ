from dataclasses import dataclass
from math import fsum

from app.matching.config import ALGORITHM_VERSION, MatchingWeights
from app.matching.eligibility import Eligibility
from app.matching.types import CandidateInput, DonationInput


@dataclass(frozen=True)
class Criterion:
    name: str
    score: float
    weight: float
    contribution: float
    reason: str


@dataclass(frozen=True)
class Recommendation:
    ngo_id: int
    requirement_id: int
    score: float
    distance_km: float
    pickup_minutes: float
    criteria: tuple[Criterion, ...]
    algorithm_version: str = ALGORITHM_VERSION

    @property
    def explanation(self) -> str:
        details = " ".join(item.reason for item in self.criteria)
        return f"NGO {self.ngo_id} scored {self.score:.2f}/100. {details}"


def score_candidate(
    donation: DonationInput,
    candidate: CandidateInput,
    eligibility: Eligibility,
    weights: MatchingWeights,
) -> Recommendation:
    """Score the eligible pair using its already computed pickup and demand data."""
    profile, requirement = candidate.profile, candidate.requirement
    distance, pickup = eligibility.distance_km, eligibility.pickup_minutes
    need, capacity = eligibility.remaining_need, eligibility.remaining_capacity
    if (
        not eligibility.eligible or profile is None or requirement is None
        or distance is None or pickup is None or need is None or capacity is None
    ):
        raise ValueError("Only eligible candidates can be scored")

    radius = profile.max_pickup_distance_km
    minutes = eligibility.remaining_minutes
    quantity, unit = donation.quantity, donation.unit
    food = donation.food_type.replace("_", "-")
    total = sum(weights.model_dump().values())

    def criterion(name: str, score: float, reason: str) -> Criterion:
        weight = getattr(weights, name)
        return Criterion(name, score, weight, score * (weight / total), reason)

    criteria = (
        criterion(
            "distance", 100 * (1 - distance / radius),
            f"Pickup is {distance:.2f} km away within a {radius:g} km radius.",
        ),
        criterion("food", 100, f"The NGO accepts {food} food."),
        criterion(
            "quantity", 100 * (min(quantity, need) / max(quantity, need)),
            f"The donation provides {quantity:g} {unit} against a remaining need of {need:g} {unit}.",
        ),
        criterion(
            "capacity", 50 + 50 * (1 - quantity / capacity),
            f"The donation fits with {capacity - quantity:g} {unit} of spare capacity.",
        ),
        criterion(
            "expiry", 100 * (1 - pickup / minutes),
            f"Pickup uses an estimated {pickup:.2f} of {minutes:.2f} minutes before expiry.",
        ),
    )
    score = min(100.0, fsum(item.contribution for item in criteria))
    return Recommendation(
        candidate.ngo_id, requirement.requirement_id, score, distance, pickup, criteria
    )
