
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.dependencies.auth import require_roles
from app.models.user import User
from app.schemas.auth import UserResponse


router = APIRouter(
    prefix="/admin",
    tags=["Admin"]
)


@router.patch(
    "/users/{user_id}/verify",
    response_model=UserResponse
)
def verify_ngo(
    user_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_roles("admin"))
):
    user = db.get(User, user_id)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    if user.role != "ngo":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only NGO accounts can be verified"
        )

    if user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="NGO account is already verified"
        )

    user.is_verified = True

    db.commit()
    db.refresh(user)

    return user
