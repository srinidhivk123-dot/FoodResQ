from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.ngo_requirement import NgoRequirement
from app.schemas.ngo_requirement import NgoRequirementCreate, NgoRequirementUpdate
from app.services.ngo_common import NgoConflict, save_record
from app.services.reservations import lock_record, reservations


def create_requirement(db: Session, ngo_id: int, data: NgoRequirementCreate) -> NgoRequirement:
    record = NgoRequirement(ngo_id=ngo_id, **data.model_dump())
    return save_record(db, record)


def get_requirement(db: Session, ngo_id: int, requirement_id: int) -> NgoRequirement | None:
    return db.scalar(
        select(NgoRequirement).where(
            NgoRequirement.ngo_id == ngo_id,
            NgoRequirement.id == requirement_id
        )
    )


def update_requirement(
    db: Session, ngo_id: int, requirement_id: int, data: NgoRequirementUpdate
) -> NgoRequirement | None:
    record = lock_record(db, NgoRequirement, requirement_id)
    if record is None or record.ngo_id != ngo_id:
        return None
    reserved = reservations(db, requirement_id).get(requirement_id, 0)
    if reserved and (
        (data.max_capacity is not None and data.max_capacity < reserved)
        or (data.unit is not None and data.unit != record.unit)
        or (data.food_type is not None and data.food_type != record.food_type)
    ):
        db.rollback()
        raise NgoConflict("Changes conflict with reserved donations")
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(record, field, value)
    return save_record(db, record)


def list_requirements(db: Session, ngo_id: int) -> list[NgoRequirement]:
    query = (
        select(NgoRequirement)
        .where(NgoRequirement.ngo_id == ngo_id)
        .order_by(NgoRequirement.id)
    )
    return list(db.scalars(query))
