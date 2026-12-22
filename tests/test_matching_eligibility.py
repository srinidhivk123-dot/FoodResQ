from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from app.matching.config import MatchingConfig
from app.matching.eligibility import Rejection, evaluate_eligibility, validate_donation
from app.matching.types import DonationInput
from tests.matching_data import DONATION, NEED, NOW, PROFILE, candidate


def test_exact_capacity_and_partial_need():
    result = evaluate_eligibility(DonationInput(**DONATION), candidate(), NOW)
    assert result.eligible
    assert result.remaining_capacity == 8
    assert result.remaining_need == 7
    assert result.remaining_minutes == 60
    assert result.pickup_minutes == 15


@pytest.mark.parametrize("changes,reason", [
    ({"role": "donor"}, Rejection.WRONG_ROLE),
    ({"is_active": False}, Rejection.INACTIVE),
    ({"is_verified": False}, Rejection.UNVERIFIED),
    ({"profile": None}, Rejection.NO_PROFILE),
    ({"profile": PROFILE | {"is_accepting_donations": False}}, Rejection.PAUSED),
    ({"requirement": None}, Rejection.NO_REQUIREMENT),
    ({"requirement": NEED | {"is_active": False}}, Rejection.NO_REQUIREMENT),
    ({"requirement": NEED | {"food_type": "non_vegetarian"}}, Rejection.FOOD),
    ({"requirement": NEED | {"unit": "plates", "max_capacity": 1}}, Rejection.UNIT),
    ({"requirement": NEED | {"reserved_quantity": 3}}, Rejection.CAPACITY),
    ({"requirement": NEED | {"required_quantity": 2}}, Rejection.NO_NEED),
    ({"profile": PROFILE | {"pickup_preparation_minutes": 50}}, Rejection.TIME),
])
def test_candidate_rejection(changes, reason):
    result = evaluate_eligibility(DonationInput(**DONATION), candidate(**changes), NOW)
    assert not result.eligible
    assert result.reasons == (reason,)


@pytest.mark.parametrize("changes,message", [
    ({"status": "matched"}, "available"),
    ({"expires_at": NOW}, "expired"),
    ({"expires_at": NOW - timedelta(seconds=1)}, "expired"),
    ({"pickup": None}, "latitude"),
])
def test_invalid_donation(changes, message):
    with pytest.raises(ValueError, match=message):
        validate_donation(DonationInput(**(DONATION | changes)), NOW)


def test_naive_sqlite_utc_and_offset():
    donation = DonationInput(**(DONATION | {"expires_at": datetime(2026, 1, 1, 1)}))
    assert validate_donation(donation, NOW.astimezone(timezone(timedelta(hours=5.5)))) == 60


def test_travel_and_radius():
    donation = DonationInput(**DONATION)
    profile = PROFILE | {"location": dict(latitude=0, longitude=1)}
    result = evaluate_eligibility(donation, candidate(profile=profile), NOW)
    assert result.reasons == (Rejection.DISTANCE, Rejection.TIME)
    profile["max_pickup_distance_km"] = result.distance_km
    config = MatchingConfig(travel_speed_kmh=150, safety_buffer_minutes=0)
    result = evaluate_eligibility(donation, candidate(profile=profile), NOW, config)
    assert result.eligible
    assert result.pickup_minutes == pytest.approx(49.478, abs=0.001)


def test_fractional_capacity():
    donation = DonationInput(**(DONATION | {"quantity": 0.2}))
    need = NEED | {"reserved_quantity": 0.1, "max_capacity": 0.3}
    assert evaluate_eligibility(donation, candidate(requirement=need), NOW).eligible


@pytest.mark.parametrize("changes", [{"travel_speed_kmh": 0}, {"safety_buffer_minutes": -1}])
def test_invalid_config(changes):
    with pytest.raises(ValidationError):
        MatchingConfig(**changes)


def test_settings_override(monkeypatch):
    from app.core.config import Settings

    monkeypatch.setenv("MATCHING__TRAVEL_SPEED_KMH", "17")
    assert Settings().matching.travel_speed_kmh == 17
