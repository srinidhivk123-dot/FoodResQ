from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.dependencies.auth import require_roles
from app.models import Donation, DonationMatch, NgoProfile, NgoRequirement, User
from app.models.volunteer import Assignment, VolunteerProfile
from app.schemas.volunteer import AssignmentView, AssignRequest, Profile, ProfileInput
from app.services.donation import to_utc, transition
from app.services.reservations import lock_record

router = APIRouter(tags=["Volunteer coordination"])
Database = Annotated[Session, Depends(get_db)]
Volunteer = Annotated[User, Depends(require_roles("volunteer"))]
Admin = Annotated[User, Depends(require_roles("admin"))]


@router.put("/volunteer/profile", response_model=Profile)
def save_profile(data: ProfileInput, db: Database, volunteer: Volunteer):
    lock_record(db, User, volunteer.id)
    profile = db.get(VolunteerProfile, volunteer.id, with_for_update=True)
    if profile is None:
        profile = VolunteerProfile(id=volunteer.id)
        db.add(profile)
    profile.transport = data.transport
    profile.available = data.available
    db.commit()
    return profile


@router.get("/volunteer/profile", response_model=Profile)
def get_profile(db: Database, volunteer: Volunteer):
    profile = db.get(VolunteerProfile, volunteer.id)
    if profile is None:
        raise HTTPException(404, "Create a volunteer profile first")
    return profile


@router.get("/admin/volunteers", response_model=list[Profile])
def available_volunteers(db: Database, admin: Admin):
    busy = select(Assignment.donation_id).where(
        Assignment.active_volunteer_id == VolunteerProfile.id
    ).exists()
    return db.scalars(
        select(VolunteerProfile).join(User, User.id == VolunteerProfile.id)
        .where(User.role == "volunteer", User.is_active.is_(True),
               VolunteerProfile.available.is_(True), ~busy)
        .order_by(VolunteerProfile.id)
    ).all()


def assignment_views(db: Session, volunteer_id: int, donation_id: int | None = None):
    query = (
        select(Assignment, Donation, NgoProfile)
        .join(Donation, Donation.id == Assignment.donation_id)
        .outerjoin(DonationMatch, DonationMatch.active_donation_id == Donation.id)
        .outerjoin(NgoRequirement, NgoRequirement.id == DonationMatch.requirement_id)
        .outerjoin(NgoProfile, NgoProfile.ngo_id == NgoRequirement.ngo_id)
        .where(Assignment.volunteer_id == volunteer_id)
        .order_by(Assignment.assigned_at.desc())
    )
    if donation_id is not None:
        query = query.where(Donation.id == donation_id)
    return [
        AssignmentView(
            donation_id=d.id, volunteer_id=volunteer_id, status=d.status,
            assigned_at=to_utc(a.assigned_at), title=d.title, quantity=d.quantity,
            unit=d.unit, expires_at=to_utc(d.expires_at),
            pickup_address=d.pickup_address if a.active_volunteer_id else None,
            dropoff_latitude=ngo.latitude if ngo and a.active_volunteer_id else None,
            dropoff_longitude=ngo.longitude if ngo and a.active_volunteer_id else None,
        )
        for a, d, ngo in db.execute(query)
    ]


@router.get("/volunteer/assignments")
def assignments(db: Database, volunteer: Volunteer) -> list[AssignmentView]:
    return assignment_views(db, volunteer.id)


def advance(db: Session, donation: Donation, actor: User, status: str):
    try:
        transition(db, donation, status, actor, "Volunteer coordination")
    except (IntegrityError, ValueError) as error:
        db.rollback()
        raise HTTPException(409, "Assignment unavailable or invalid donation transition") from error


@router.post("/admin/donations/{donation_id}/assign", status_code=201)
def assign(donation_id: int, data: AssignRequest, db: Database, admin: Admin) -> AssignmentView:
    donation = lock_record(db, Donation, donation_id)
    if donation is None:
        raise HTTPException(404, "Donation not found")
    if donation.status != "accepted":
        raise HTTPException(409, "An accepted donation is required")
    user = lock_record(db, User, data.volunteer_id)
    profile = db.get(VolunteerProfile, data.volunteer_id, with_for_update=True)
    if user is None or user.role != "volunteer" or profile is None:
        raise HTTPException(404, "Volunteer profile not found")
    if not user.is_active or not profile.available:
        raise HTTPException(409, "Volunteer unavailable")
    db.add(Assignment(donation_id=donation_id, volunteer_id=user.id,
                      active_volunteer_id=user.id, assigned_by=admin.id,
                      assigned_at=datetime.now(UTC)))
    advance(db, donation, admin, "assigned")
    return assignment_views(db, data.volunteer_id, donation_id)[0]


def confirm(db: Session, donation_id: int, volunteer: User, status: str) -> AssignmentView:
    donation = lock_record(db, Donation, donation_id)
    assignment = db.get(Assignment, donation_id, with_for_update=True, populate_existing=True)
    if assignment is None or assignment.volunteer_id != volunteer.id:
        raise HTTPException(404, "Assignment not found")
    if assignment.active_volunteer_id is None:
        raise HTTPException(409, "Assignment closed")
    advance(db, donation, volunteer, status)
    return assignment_views(db, volunteer.id, donation_id)[0]


@router.post("/volunteer/assignments/{donation_id}/pickup")
def pickup(donation_id: int, db: Database, volunteer: Volunteer) -> AssignmentView:
    return confirm(db, donation_id, volunteer, "picked_up")


@router.post("/volunteer/assignments/{donation_id}/deliver")
def deliver(donation_id: int, db: Database, volunteer: Volunteer) -> AssignmentView:
    return confirm(db, donation_id, volunteer, "delivered")
