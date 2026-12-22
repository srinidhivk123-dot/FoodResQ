from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.dependencies.auth import require_roles
from app.schemas.matching import MatchRequest, MatchResponse, RankingResponse
from app.models.user import User
from app.services import matching
from contextlib import contextmanager
from app.matching.eligibility import DonationUnavailable
from app.services.matching import InvalidDonation, get_recommendations


admin_only = require_roles("admin")
router = APIRouter(
    prefix="/admin",
    tags=["Matching"],
    dependencies=[Depends(admin_only)],
)


@router.get("/donations/{donation_id}/recommendations", response_model=RankingResponse)
def recommendations(donation_id: int, db: Session = Depends(get_db)) -> RankingResponse:
    """Preview ranked NGO requirements without reserving capacity or changing status."""
    try:
        ranking = get_recommendations(db, donation_id)
    except DonationUnavailable as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except InvalidDonation as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    if ranking is None:
        raise HTTPException(status_code=404, detail="Donation not found")
    return RankingResponse.model_validate(ranking)


@contextmanager
def match_errors():
    try:
        yield
    except matching.MatchNotFound as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except matching.MatchConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.post("/donations/{donation_id}/matches", response_model=MatchResponse, status_code=201)
def confirm(
    donation_id: int, data: MatchRequest,
    db: Session = Depends(get_db), admin: User = Depends(admin_only),
):
    with match_errors():
        return matching.confirm_match(db, donation_id, data.requirement_id, admin)


@router.get("/donations/{donation_id}/matches", response_model=list[MatchResponse])
def history(donation_id: int, db: Session = Depends(get_db)):
    with match_errors():
        return matching.match_history(db, donation_id)


@router.post("/matches/{match_id}/release", response_model=MatchResponse)
def release(match_id: int, db: Session = Depends(get_db), admin: User = Depends(admin_only)):
    with match_errors():
        return matching.release_match(db, match_id, admin)
