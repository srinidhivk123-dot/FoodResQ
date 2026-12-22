from typing import TypeVar

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import NgoProfile, NgoRequirement


Record = TypeVar("Record", NgoProfile, NgoRequirement)


class NgoConflict(Exception):
    pass


def save_record(db: Session, record: Record) -> Record:
    db.add(record)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise NgoConflict("NGO record conflicts with existing data") from error
    db.refresh(record)
    return record
