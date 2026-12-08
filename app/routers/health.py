
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.schemas.health import HealthResponse, RootResponse
from app.services.health import check_database_connection


router = APIRouter()


@router.get("/", response_model=RootResponse)
def home():
    return RootResponse(
        message="Welcome to FoodResQ!",
        status="Backend is running"
    )


@router.get("/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)):
    if not check_database_connection(db):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection failed"
        )

    return HealthResponse(
        status="healthy",
        application="FoodResQ",
        database="connected"
    )
