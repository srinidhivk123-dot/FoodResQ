from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from app.matching.config import MatchingConfig
from app.matching.distance import haversine_km
from app.matching.types import CandidateInput, DonationInput
from app.schemas.donation import normalize_datetime


class Rejection(StrEnum):
    WRONG_ROLE = "wrong_role"
    INACTIVE = "inactive_account"
    UNVERIFIED = "unverified_ngo"
    NO_PROFILE = "missing_profile"
    PAUSED = "not_accepting_donations"
    NO_REQUIREMENT = "no_active_requirement"
    FOOD = "incompatible_food_type"
    UNIT = "incompatible_unit"
    NO_NEED = "no_remaining_need"
    CAPACITY = "insufficient_capacity"
    DISTANCE = "outside_pickup_radius"
    TIME = "insufficient_pickup_time"


@dataclass(frozen=True)
class Eligibility:
    reasons: tuple[Rejection, ...]
    remaining_minutes: float
    distance_km: float | None = None
    pickup_minutes: float | None = None
    remaining_need: float | None = None
    remaining_capacity: float | None = None

    @property
    def eligible(self) -> bool:
        return not self.reasons


class DonationUnavailable(ValueError):
    pass


class MissingPickup(ValueError):
    pass


def validate_donation(donation: DonationInput, now: datetime) -> float:
    """Return usable minutes or fail before evaluating any candidates."""
    if donation.status != "available":
        raise DonationUnavailable("Donation must be available")
    remaining = normalize_datetime(donation.expires_at) - normalize_datetime(now)
    if remaining.total_seconds() <= 0:
        raise DonationUnavailable("Donation has expired")
    if donation.pickup is None:
        raise MissingPickup("Provide both pickup latitude and longitude before matching")
    return remaining.total_seconds() / 60


def evaluate_eligibility(
    donation: DonationInput,
    candidate: CandidateInput,
    now: datetime,
    config: MatchingConfig = MatchingConfig(),
) -> Eligibility:
    minutes = validate_donation(donation, now)
    reasons: list[Rejection] = []
    if candidate.role != "ngo":
        reasons.append(Rejection.WRONG_ROLE)
    if not candidate.is_active:
        reasons.append(Rejection.INACTIVE)
    if not candidate.is_verified:
        reasons.append(Rejection.UNVERIFIED)
    if reasons:
        return Eligibility(tuple(reasons), minutes)

    profile = candidate.profile
    distance = pickup = None
    if profile is None:
        reasons.append(Rejection.NO_PROFILE)
    else:
        if not profile.is_accepting_donations:
            reasons.append(Rejection.PAUSED)
        assert donation.pickup is not None
        distance = haversine_km(donation.pickup, profile.location)
        if distance > profile.max_pickup_distance_km:
            reasons.append(Rejection.DISTANCE)
        pickup = (
            profile.pickup_preparation_minutes
            + distance * 60 / config.travel_speed_kmh
            + config.safety_buffer_minutes
        )
        if pickup >= minutes:
            reasons.append(Rejection.TIME)

    requirement = candidate.requirement
    need = capacity = None
    if requirement is None or not requirement.is_active:
        reasons.append(Rejection.NO_REQUIREMENT)
    else:
        if requirement.food_type != donation.food_type:
            reasons.append(Rejection.FOOD)
        if requirement.unit != donation.unit:
            reasons.append(Rejection.UNIT)
        else:
            # Subtract in decimal so a reservation of 0.1 leaves 0.2 out of 0.3.
            reserved = Decimal(str(requirement.reserved_quantity))
            need = max(0.0, float(Decimal(str(requirement.required_quantity)) - reserved))
            capacity = max(0.0, float(Decimal(str(requirement.max_capacity)) - reserved))
            if need == 0:
                reasons.append(Rejection.NO_NEED)
            if donation.quantity > capacity:
                reasons.append(Rejection.CAPACITY)

    return Eligibility(tuple(reasons), minutes, distance, pickup, need, capacity)
