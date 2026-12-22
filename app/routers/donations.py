
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.dependencies.auth import (
    get_current_user,
    require_verified_ngo
)
from app.models.user import User
from app.schemas.donation import (
    DonationCreate,
    DonationUpdate,
    DonationResponse,
    DonationAuditResponse,
    TransitionRequest
)
from app.services.donation import (
    create_donation,
    list_donations,
    get_donation,
    update_donation,
    transition,
    get_donation_history,
    expire_due_donations
)


router = APIRouter(
    prefix="/donations",
    tags=["Donations"]
)


def check_donation_access(
    donation,
    user: User
):
    if user.role == "admin":
        return

    if user.role == "donor" and donation.donor_id == user.id:
        return

    if user.role == "ngo" and donation.status == "available":
        return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to access this donation"
    )


@router.post(
    "/",
    response_model=DonationResponse,
    status_code=status.HTTP_201_CREATED
)
def create(
    data: DonationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != "donor":
        raise HTTPException(
            status_code=403,
            detail="Only donors can create donations"
        )

    return create_donation(db, current_user, data)


@router.get(
    "/",
    response_model=list[DonationResponse]
)
def list_all(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role not in {"donor", "ngo", "admin"}:
        raise HTTPException(status_code=403, detail="Access denied")

    if current_user.role == "ngo" and not current_user.is_verified:
        raise HTTPException(status_code=403, detail="NGO verification required")

    return list_donations(db, current_user)


@router.post("/expire-due")
def expire_due(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")

    count = expire_due_donations(db, current_user)

    return {
        "message": "Expiry processing completed",
        "expired_count": count
    }


@router.get(
    "/{donation_id}",
    response_model=DonationResponse
)
def get_one(
    donation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    donation = get_donation(db, donation_id)

    if donation is None:
        raise HTTPException(status_code=404, detail="Donation not found")

    check_donation_access(donation, current_user)

    if current_user.role == "ngo" and not current_user.is_verified:
        raise HTTPException(status_code=403, detail="NGO verification required")

    return donation


@router.patch(
    "/{donation_id}",
    response_model=DonationResponse
)
def update(
    donation_id: int,
    data: DonationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    donation = get_donation(db, donation_id)

    if donation is None:
        raise HTTPException(status_code=404, detail="Donation not found")

    if current_user.role != "admin":
        if current_user.role != "donor" or donation.donor_id != current_user.id:
            raise HTTPException(status_code=403, detail="Access denied")

    if donation.status != "available":
        raise HTTPException(
            status_code=400,
            detail="Only available donations can be edited"
        )

    try:
        return update_donation(db, donation, data)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))



@router.post(
    "/{donation_id}/transition",
    response_model=DonationResponse
)
def change_status(
    donation_id: int,
    data: TransitionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    donation = get_donation(db, donation_id)

    if donation is None:
        raise HTTPException(
            status_code=404,
            detail="Donation not found"
        )

    if current_user.role == "donor":
        if (
            donation.donor_id != current_user.id
            or data.new_status != "cancelled"
        ):
            raise HTTPException(
                status_code=403,
                detail="Access denied"
            )

    elif current_user.role == "ngo":
        raise HTTPException(
            status_code=403,
            detail="Use /ngo/matches/{match_id}/accept or /ngo/matches/{match_id}/decline"
        )

    elif current_user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Access denied"
        )

    if data.new_status == "assigned":
        raise HTTPException(status_code=403, detail="Use the admin assignment endpoint")
    if data.new_status in {"matched", "accepted"}:
        raise HTTPException(status_code=403, detail="Use the dedicated matching workflow")

    try:
        return transition(
            db=db,
            donation=donation,
            new_status=data.new_status,
            actor=current_user,
            reason=data.reason
        )
    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )



@router.get(
    "/{donation_id}/history",
    response_model=list[DonationAuditResponse]
)
def history(
    donation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    donation = get_donation(db, donation_id)

    if donation is None:
        raise HTTPException(status_code=404, detail="Donation not found")

    if current_user.role != "admin":
        if current_user.role != "donor" or donation.donor_id != current_user.id:
            raise HTTPException(status_code=403, detail="Access denied")

    entries = get_donation_history(db, donation_id)
    if current_user.role == "admin":
        return entries
    history_rows = []
    for entry in entries:
        row = DonationAuditResponse.model_validate(entry)
        if entry.previous_status == "matched" and entry.new_status in {"available", "accepted"}:
            row.actor_id = None
        history_rows.append(row)
    return history_rows
