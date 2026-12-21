
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.donation import Donation
from app.models.donation_audit import DonationAudit
from app.models.user import User
from app.schemas.donation import DonationCreate, DonationUpdate


ALLOWED_TRANSITIONS = {
    "available": {"matched", "cancelled", "expired"},
    "matched": {"accepted", "available", "cancelled", "expired"},
    "accepted": {"assigned", "cancelled", "expired"},
    "assigned": {"picked_up", "cancelled", "expired"},
    "picked_up": {"delivered"},
    "delivered": set(),
    "cancelled": set(),
    "expired": set()
}


def to_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def create_donation(
    db: Session,
    donor: User,
    data: DonationCreate
) -> Donation:
    donation = Donation(
        donor_id=donor.id,
        **data.model_dump()
    )

    db.add(donation)
    db.flush()

    db.add(
        DonationAudit(
            donation_id=donation.id,
            previous_status=None,
            new_status="available",
            actor_id=donor.id,
            reason="Donation created"
        )
    )

    db.commit()
    db.refresh(donation)

    return donation


def list_donations(
    db: Session,
    user: User
) -> list[Donation]:
    query = select(Donation)

    if user.role == "donor":
        query = query.where(Donation.donor_id == user.id)

    elif user.role == "ngo":
        query = query.where(Donation.status == "available")

    elif user.role != "admin":
        return []

    return list(
        db.scalars(
            query.order_by(Donation.created_at.desc())
        ).all()
    )


def get_donation(
    db: Session,
    donation_id: int
) -> Donation | None:
    return db.get(Donation, donation_id)


def update_donation(
    db: Session,
    donation: Donation,
    data: DonationUpdate
) -> Donation:
    updates = data.model_dump(exclude_unset=True)

    prepared_at = updates.get("prepared_at", donation.prepared_at)
    expires_at = updates.get("expires_at", donation.expires_at)

    if to_utc(expires_at) <= to_utc(prepared_at):
        raise ValueError("Expiry time must be after preparation time")

    if to_utc(expires_at) <= datetime.now(timezone.utc):
        raise ValueError("Expiry time must be in the future")

    for field, value in updates.items():
        setattr(donation, field, value)

    db.commit()
    db.refresh(donation)

    return donation



def transition(
    db: Session,
    donation: Donation,
    new_status: str,
    actor: User,
    reason: str | None = None,
    commit: bool = True
) -> Donation:
    allowed = ALLOWED_TRANSITIONS.get(donation.status, set())

    if new_status not in allowed:
        raise ValueError(
            f"Invalid donation transition: "
            f"{donation.status} -> {new_status}"
        )

    if new_status == "expired":
        if to_utc(donation.expires_at) > datetime.now(timezone.utc):
            raise ValueError(
                "Donation cannot expire before its expiry time"
            )

    previous_status = donation.status
    donation.status = new_status

    db.add(
        DonationAudit(
            donation_id=donation.id,
            previous_status=previous_status,
            new_status=new_status,
            actor_id=actor.id,
            reason=reason
        )
    )

    if commit:
        db.commit()
        db.refresh(donation)
    else:
        db.flush()

    return donation


def get_donation_history(
    db: Session,
    donation_id: int
) -> list[DonationAudit]:
    query = (
        select(DonationAudit)
        .where(DonationAudit.donation_id == donation_id)
        .order_by(DonationAudit.created_at.asc())
    )

    return list(db.scalars(query).all())



def expire_due_donations(
    db: Session,
    admin: User
) -> int:
    donations = db.scalars(
        select(Donation).where(
            Donation.status.in_(
                ["available", "matched", "accepted", "assigned"]
            )
        )
    ).all()

    now = datetime.now(timezone.utc)
    expired_count = 0

    try:
        for donation in donations:
            if to_utc(donation.expires_at) <= now:
                transition(
                    db=db,
                    donation=donation,
                    new_status="expired",
                    actor=admin,
                    reason="Automatically expired after expiry time",
                    commit=False
                )
                expired_count += 1

        db.commit()

    except Exception:
        db.rollback()
        raise

    return expired_count
