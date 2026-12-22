from decimal import Decimal

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.donation_match import DonationMatch


def lock_record(db: Session, model, key: int):
    """Acquire SQLite's writer lock before reading, or a row lock on MySQL."""
    if db.get_bind().dialect.name == "sqlite":
        column = getattr(model, "updated_at", model.id)
        db.execute(
            update(model).where(model.id == key)
            .values({column: column})
            .execution_options(synchronize_session=False)
        )
    return db.get(model, key, with_for_update=True, populate_existing=True)


def reservations(db: Session, requirement_id: int | None = None) -> dict[int, float]:
    query = select(DonationMatch.requirement_id, DonationMatch.quantity).where(
        DonationMatch.active_donation_id.is_not(None)
    )
    if requirement_id is not None:
        query = query.where(DonationMatch.requirement_id == requirement_id).with_for_update()
    totals: dict[int, Decimal] = {}
    for key, quantity in db.execute(query):
        totals[key] = totals.get(key, Decimal(0)) + Decimal(str(quantity))
    return {key: float(value) for key, value in totals.items()}
