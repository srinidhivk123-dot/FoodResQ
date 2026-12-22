from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from sqlalchemy.orm import Session

from ai.agents import coordinator
from app.core.config import settings
from app.database.connection import get_db
from app.dependencies.auth import require_roles
from app.matching.eligibility import DonationUnavailable
from app.models import Assignment
from app.schemas.matching import RecommendationResponse
from app.schemas.volunteer import Profile
from app.services.donation import get_donation, to_utc
from app.services.matching import InvalidDonation, get_recommendations
from app.services.volunteer import list_available

router = APIRouter(prefix="/admin", tags=["Coordination"],
                   dependencies=[Depends(require_roles("admin"))])


class BriefingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    use_bedrock: StrictBool = False


class Briefing(BaseModel):
    donation_id: int
    status: str
    generated_at: datetime
    minutes_until_expiry: int
    review_step: str
    advisory_only: Literal[True] = True
    recommendations: list[RecommendationResponse] = Field(default_factory=list)
    volunteers: list[Profile] = Field(default_factory=list)
    summary_status: Literal["local", "unavailable", "bedrock"] = "local"
    ai_summary: str | None = None

    def facts(self) -> dict:
        # Explicit allowlist. Exclude identifiers, free text and location data.
        return {
            "status": self.status,
            "review_step": self.review_step,
            "minutes_until_expiry": self.minutes_until_expiry,
            "eligible_matches": len(self.recommendations) if self.status == "available" else None,
            "available_volunteers": len(self.volunteers) if self.status == "accepted" else None,
            "top_score": self.recommendations[0].score if self.recommendations else None,
            "pickup_minutes": self.recommendations[0].pickup_minutes if self.recommendations else None,
        }


@router.post("/donations/{donation_id}/briefing")
def briefing(donation_id: Annotated[int, Path(gt=0, le=2**63 - 1)],
             request: BriefingRequest, response: Response,
             db: Session = Depends(get_db)) -> Briefing:
    """Review the next human decision without changing the rescue."""
    response.headers["Cache-Control"] = "no-store"
    donation = get_donation(db, donation_id)
    if donation is None:
        raise HTTPException(404, "Donation not found")
    now = datetime.now(UTC)
    seconds = (to_utc(donation.expires_at) - now).total_seconds()
    status = donation.status
    if status not in {"available", "matched", "accepted", "assigned", "picked_up"}:
        raise HTTPException(409, "Donation is closed or has an unsupported status")
    if seconds <= 0 and status != "picked_up":
        raise HTTPException(409, "Donation overdue. Review expiry before coordinating.")

    result = Briefing(donation_id=donation_id, status=status, generated_at=now,
                      minutes_until_expiry=max(0, int(seconds // 60)),
                      review_step="Review the donation status.")
    if status == "available":
        try:
            ranking = get_recommendations(db, donation_id)
        except InvalidDonation as error:
            raise HTTPException(422, str(error)) from error
        except DonationUnavailable as error:
            raise HTTPException(409, str(error)) from error
        if ranking is None:
            raise HTTPException(404, "Donation not found")
        result.recommendations = [
            RecommendationResponse.model_validate(row) for row in ranking.recommendations
        ]
        result.review_step = (
            "Admin reviews ranked requirements and confirms a match."
            if result.recommendations else "No eligible requirement. Review NGO needs and pickup constraints."
        )
    elif status == "matched":
        result.review_step = "Await the NGO's acceptance or decline."
    elif status == "accepted":
        result.volunteers = [Profile.model_validate(v) for v in list_available(db)]
        result.review_step = (
            "Admin checks transport and confirms a volunteer assignment."
            if result.volunteers else "No available volunteers. Recheck availability before expiry."
        )
    elif status == "picked_up" and seconds <= 0:
        result.review_step = "Escalate the overdue delivery to an admin for review."
    else:
        step = "pickup" if status == "assigned" else "delivery"
        if db.get(Assignment, donation_id) is None:
            result.review_step = f"Admin reviews the legacy donation before confirming {step}."
        else:
            result.review_step = f"Await {step} confirmation from the assigned volunteer."

    if request.use_bedrock:
        result.summary_status = "unavailable"
        if settings.bedrock_model_id and settings.bedrock_region:
            db.close()  # Release the database connection before remote inference.
            try:
                result.ai_summary = coordinator.summarize(
                    result.facts(), settings.bedrock_model_id, settings.bedrock_region
                )
            except Exception:
                # Provider failures must not expose credentials or hide local guidance.
                return result
            result.summary_status = "bedrock"
    return result
