from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.dependencies.auth import require_roles
from app.models import Assignment, Donation, DonationMatch, NgoRequirement, User
from app.services.donation import ALLOWED_TRANSITIONS

router = APIRouter(prefix="/admin", tags=["Analytics"])


class Participant(BaseModel):
    id: int
    name: str
    total: int
    completed: int


class Report(BaseModel):
    generated_at: datetime
    since: datetime | None
    total: int
    statuses: dict[str, int]
    rescued: dict[str, float]
    ngos: list[Participant]
    volunteers: list[Participant]


@router.get("/dashboard", include_in_schema=False)
def dashboard():
    return FileResponse(Path(__file__).resolve().parents[1] / "dashboard.html")


@router.get("/analytics")
def analytics(
    response: Response,
    period: Literal["7d", "30d", "90d", "all"] = "all",
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
) -> Report:
    """Current outcomes for donations created during a rolling UTC window."""
    response.headers["Cache-Control"] = "no-store"
    now = datetime.now(UTC)
    since = None if period == "all" else now - timedelta(days=int(period[:-1]))
    filters = [Donation.created_at <= now]
    if since:
        filters.append(Donation.created_at >= since)

    statuses = dict.fromkeys(ALLOWED_TRANSITIONS, 0)
    statuses.update(db.execute(
        select(Donation.status, func.count()).where(*filters).group_by(Donation.status)
    ).all())
    # Match the matching engine's unit normalization and decimal arithmetic.
    quantities = select(Donation.unit, Donation.quantity).where(
        *filters, Donation.status == "delivered"
    ).execution_options(yield_per=1000)
    totals: dict[str, Decimal] = {}
    for raw_unit, quantity in db.execute(quantities):
        unit = raw_unit.strip().lower()
        totals[unit] = totals.get(unit, Decimal(0)) + Decimal(str(quantity))
    rescued = {unit: float(totals[unit]) for unit in sorted(totals)}

    def participants(source, completed):
        count = func.count()
        query = (
            source.add_columns(User.id, User.name, count, func.sum(case((completed, 1), else_=0)))
            .where(*filters).group_by(User.id, User.name).order_by(count.desc(), User.id)
        )
        return [Participant(id=key, name=name, total=total, completed=done)
                for key, name, total, done in db.execute(query)]

    ngos = participants(
        select().select_from(DonationMatch)
        .join(Donation, Donation.id == DonationMatch.donation_id)
        .join(NgoRequirement, NgoRequirement.id == DonationMatch.requirement_id)
        .join(User, User.id == NgoRequirement.ngo_id),
        DonationMatch.status == "completed",
    )
    volunteers = participants(
        select().select_from(Assignment)
        .join(Donation, Donation.id == Assignment.donation_id)
        .join(User, User.id == Assignment.volunteer_id),
        Donation.status == "delivered",
    )
    return Report(generated_at=now, since=since, total=sum(statuses.values()),
                  statuses=statuses, rescued=rescued, ngos=ngos, volunteers=volunteers)
