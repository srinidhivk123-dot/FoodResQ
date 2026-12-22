from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Assignment, User, VolunteerProfile


def list_available(db: Session) -> list[VolunteerProfile]:
    busy = select(Assignment.donation_id).where(
        Assignment.active_volunteer_id == VolunteerProfile.id
    ).exists()
    return list(db.scalars(
        select(VolunteerProfile).join(User, User.id == VolunteerProfile.id)
        .where(User.role == "volunteer", User.is_active.is_(True),
               VolunteerProfile.available.is_(True), ~busy)
        .order_by(VolunteerProfile.id)
    ))
