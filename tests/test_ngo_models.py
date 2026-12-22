import pytest
from sqlalchemy.exc import IntegrityError

from app.models import NgoProfile, NgoRequirement, User


@pytest.fixture
def ngo(db_session) -> User:
    user = User(name="Care", role="ngo", email="care@example.org", hashed_password="unused")
    db_session.add(user)
    db_session.flush()
    return user


def profile(ngo_id: int, **changes) -> NgoProfile:
    fields = dict(latitude=10, longitude=76, max_pickup_distance_km=15,
                  pickup_preparation_minutes=0)
    return NgoProfile(ngo_id=ngo_id, **(fields | changes))


def requirement(ngo_id: int, **changes) -> NgoRequirement:
    fields = dict(food_type="vegetarian", unit=" KG ", required_quantity=5, max_capacity=10)
    return NgoRequirement(ngo_id=ngo_id, **(fields | changes))


def test_ngo_relationships(db_session, ngo):
    db_session.add_all([profile(ngo.id), requirement(ngo.id),
                        requirement(ngo.id, unit="plates")])
    db_session.commit()
    assert ngo.ngo_profile.ngo is ngo
    assert not ngo.ngo_profile.is_accepting_donations
    assert {r.unit for r in ngo.ngo_requirements} == {"kg", "plates"}
    assert all(r.ngo is ngo and r.is_active for r in ngo.ngo_requirements)


@pytest.mark.parametrize("factory", [profile, requirement])
def test_unknown_owner_rejected(db_session, factory):
    db_session.add(factory(999))
    with pytest.raises(IntegrityError):
        db_session.flush()


@pytest.mark.parametrize("factory", [profile, requirement])
def test_duplicate_rejected(db_session, ngo, factory):
    duplicate = factory(ngo.id)
    if factory is requirement:
        duplicate.unit = "kg"
    db_session.add_all([factory(ngo.id), duplicate])
    with pytest.raises(IntegrityError):
        db_session.flush()


@pytest.mark.parametrize("factory, changes", [
    (profile, {"latitude": 91}),
    (profile, {"longitude": -181}),
    (profile, {"max_pickup_distance_km": 0}),
    (profile, {"pickup_preparation_minutes": -1}),
    (requirement, {"required_quantity": 0}),
    (requirement, {"max_capacity": -1}),
    (requirement, {"food_type": "unknown"}),
    (requirement, {"unit": " "}),
])
def test_invalid_fields(db_session, ngo, factory, changes):
    db_session.add(factory(ngo.id, **changes))
    with pytest.raises(IntegrityError):
        db_session.flush()
