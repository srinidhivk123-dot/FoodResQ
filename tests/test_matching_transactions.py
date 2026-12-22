from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session

from app.database.base import Base
from app.database.connection import enable_foreign_keys
from app.models import Donation, DonationMatch, NgoProfile, NgoRequirement, User
from app.schemas.donation import DonationCreate
from app.services.matching import MatchConflict, confirm_match
from tests.test_donations import donation_payload


@pytest.mark.parametrize("same_donation", [True, False])
def test_concurrent_confirmation(tmp_path, same_donation):
    engine = create_engine(f"sqlite:///{(tmp_path / 'race.db').as_posix()}")
    event.listen(engine, "connect", enable_foreign_keys)
    Base.metadata.create_all(engine)
    barrier = Barrier(2)

    def attempt(did):
        with Session(engine, autoflush=False) as db:
            admin = db.get(User, 1)
            barrier.wait(timeout=10)
            try:
                confirm_match(db, did, 1, admin)
                return True
            except MatchConflict:
                return False

    try:
        with Session(engine) as db:
            for key, role in enumerate(["admin", "ngo", "donor"], 1):
                db.add(User(id=key, name=role, email=role+"@example.org",
                            hashed_password="unused", role=role))
            db.flush()
            db.add(NgoProfile(ngo_id=2, latitude=13.0827, longitude=80.2707,
                              pickup_preparation_minutes=5, max_pickup_distance_km=20,
                              is_accepting_donations=True))
            db.add(NgoRequirement(id=1, ngo_id=2, food_type="vegetarian", unit="meals",
                                  required_quantity=100, max_capacity=30))
            for key in (1, 2):
                db.add(Donation(id=key, donor_id=3, **DonationCreate(**donation_payload()).model_dump()))
            db.commit()
        with ThreadPoolExecutor(max_workers=2) as pool:
            assert sum(pool.map(attempt, [1, 1 if same_donation else 2])) == 1
        with Session(engine) as db:
            assert len(db.scalars(select(DonationMatch)).all()) == 1
            assert sorted(db.scalars(select(Donation.status))) == ["available", "matched"]
    finally:
        engine.dispose()
