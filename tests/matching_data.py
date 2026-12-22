from datetime import UTC, datetime, timedelta

from app.matching.types import CandidateInput


NOW = datetime(2026, 1, 1, tzinfo=UTC)
LOCATION = dict(latitude=0, longitude=0)
DONATION = dict(
    donation_id=1, status="available", quantity=8, food_type="vegetarian",
    unit=" KG ", expires_at=NOW + timedelta(hours=1), pickup=LOCATION,
)
PROFILE = dict(
    location=LOCATION, is_accepting_donations=True,
    max_pickup_distance_km=20, pickup_preparation_minutes=5,
)
NEED = dict(
    requirement_id=3, is_active=True, food_type="vegetarian", unit="kg",
    required_quantity=9, max_capacity=10, reserved_quantity=2,
)


def candidate(**changes):
    fields = dict(ngo_id=2, role="ngo", is_active=True, is_verified=True,
                  profile=PROFILE, requirement=NEED)
    return CandidateInput(**(fields | changes))
