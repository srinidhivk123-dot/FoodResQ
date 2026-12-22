from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.dependencies.auth import require_verified_ngo
from app.models.user import User
from app.models.donation_match import DonationMatch
from app.schemas.matching import NgoMatchResponse
from app.services import matching
from app.schemas.ngo_profile import NgoProfileCreate, NgoProfileResponse, NgoProfileUpdate
from app.schemas.ngo_requirement import (
    NgoRequirementCreate,
    NgoRequirementResponse,
    NgoRequirementUpdate,
)
from app.services import ngo_profile, ngo_requirement
from app.services.ngo_common import NgoConflict


router = APIRouter(prefix="/ngo", tags=["NGO"])
Database = Annotated[Session, Depends(get_db)]
VerifiedNgo = Annotated[User, Depends(require_verified_ngo)]


def match_response(record: DonationMatch) -> NgoMatchResponse:
    # After release or decline the donor may edit the pickup details.
    return NgoMatchResponse(
        id=record.id, donation_id=record.donation_id, requirement_id=record.requirement_id,
        quantity=record.quantity, status=record.status, created_at=record.created_at,
        responded_at=record.responded_at, closed_at=record.closed_at,
        donation=record.donation if record.active_donation_id is not None else None,
    )


@router.get("/matches")
def list_matches(db: Database, ngo: VerifiedNgo) -> list[NgoMatchResponse]:
    return [match_response(row) for row in matching.ngo_matches(db, ngo.id)]


@router.get("/matches/{match_id}")
def get_match(match_id: int, db: Database, ngo: VerifiedNgo) -> NgoMatchResponse:
    rows = matching.ngo_matches(db, ngo.id, match_id)
    if not rows:
        raise HTTPException(status_code=404, detail="Match not found")
    return match_response(rows[0])


def respond(match_id: int, db: Session, ngo: User, *, accept: bool) -> NgoMatchResponse:
    try:
        return match_response(matching.respond_to_match(db, match_id, ngo, accept=accept))
    except matching.MatchNotFound as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except matching.MatchConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.post("/matches/{match_id}/accept")
def accept_match(match_id: int, db: Database, ngo: VerifiedNgo) -> NgoMatchResponse:
    return respond(match_id, db, ngo, accept=True)


@router.post("/matches/{match_id}/decline")
def decline_match(match_id: int, db: Database, ngo: VerifiedNgo) -> NgoMatchResponse:
    return respond(match_id, db, ngo, accept=False)


@router.post("/profile", response_model=NgoProfileResponse, status_code=201)
def create_profile(data: NgoProfileCreate, db: Database, ngo: VerifiedNgo):
    try:
        return ngo_profile.create_profile(db, ngo.id, data)
    except NgoConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.get("/profile", response_model=NgoProfileResponse)
def get_profile(db: Database, ngo: VerifiedNgo):
    record = ngo_profile.get_profile(db, ngo.id)
    if record is None:
        raise HTTPException(status_code=404, detail="NGO profile not found")
    return record


@router.patch("/profile", response_model=NgoProfileResponse)
def update_profile(data: NgoProfileUpdate, db: Database, ngo: VerifiedNgo):
    try:
        record = ngo_profile.update_profile(db, ngo.id, data)
    except NgoConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    if record is None:
        raise HTTPException(status_code=404, detail="NGO profile not found")
    return record


@router.post("/requirements", response_model=NgoRequirementResponse, status_code=201)
def create_requirement(data: NgoRequirementCreate, db: Database, ngo: VerifiedNgo):
    try:
        return ngo_requirement.create_requirement(db, ngo.id, data)
    except NgoConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.get("/requirements", response_model=list[NgoRequirementResponse])
def list_requirements(db: Database, ngo: VerifiedNgo):
    return ngo_requirement.list_requirements(db, ngo.id)


@router.get("/requirements/{requirement_id}", response_model=NgoRequirementResponse)
def get_requirement(requirement_id: int, db: Database, ngo: VerifiedNgo):
    record = ngo_requirement.get_requirement(db, ngo.id, requirement_id)
    if record is None:
        raise HTTPException(status_code=404, detail="NGO requirement not found")
    return record


@router.patch("/requirements/{requirement_id}", response_model=NgoRequirementResponse)
def update_requirement(requirement_id: int, data: NgoRequirementUpdate, db: Database, ngo: VerifiedNgo):
    try:
        record = ngo_requirement.update_requirement(db, ngo.id, requirement_id, data)
    except NgoConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    if record is None:
        raise HTTPException(status_code=404, detail="NGO requirement not found")
    return record
