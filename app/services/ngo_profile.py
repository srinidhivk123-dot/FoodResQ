from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.ngo_profile import NgoProfile
from app.schemas.ngo_profile import NgoProfileCreate, NgoProfileUpdate
from app.services.ngo_common import save_record


def create_profile(db: Session, ngo_id: int, data: NgoProfileCreate) -> NgoProfile:
    record = NgoProfile(ngo_id=ngo_id, **data.model_dump())
    return save_record(db, record)


def get_profile(db: Session, ngo_id: int) -> NgoProfile | None:
    return db.scalar(
        select(NgoProfile).where(
            NgoProfile.ngo_id == ngo_id
        )
    )


def update_profile(
    db: Session, ngo_id: int, data: NgoProfileUpdate
) -> NgoProfile | None:
    record = get_profile(db, ngo_id)
    if record is None:
        return None
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(record, field, value)
    return save_record(db, record)
