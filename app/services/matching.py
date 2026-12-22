from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from datetime import UTC, datetime

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.matching.eligibility import DonationUnavailable, MissingPickup
from app.matching.engine import Ranking, rank_candidates
from app.matching.types import (
    CandidateInput, DonationInput, Location, ProfileInput, RequirementInput,
)
from app.models import NgoProfile, NgoRequirement, User
from app.models.donation import Donation
from app.models.donation_match import DonationMatch
from app.services.donation import DonationExpired, get_donation, transition
from app.services.reservations import lock_record, reservations


class InvalidDonation(Exception):
    pass


def donation_input(donation: Donation) -> DonationInput:
    pickup = None
    if donation.latitude is not None and donation.longitude is not None:
        pickup = Location(latitude=donation.latitude, longitude=donation.longitude)
    return DonationInput(
        donation_id=donation.id, status=donation.status, quantity=donation.quantity,
        unit=donation.unit, food_type=donation.food_type, expires_at=donation.expires_at,
        pickup=pickup,
    )


def load_candidates(db: Session, requirement_id: int | None = None) -> Iterator[CandidateInput]:
    """Lock the selected candidate on confirmation. Previews remain read-only."""
    query = (
        select(User.id, User.role, User.is_active, User.is_verified, NgoProfile, NgoRequirement)
        .select_from(User)
        .outerjoin(NgoProfile, NgoProfile.ngo_id == User.id)
        .outerjoin(NgoRequirement, NgoRequirement.ngo_id == User.id)
        .where(User.role == "ngo", User.is_active.is_(True), User.is_verified.is_(True))
    )
    if requirement_id is not None:
        query = query.where(NgoRequirement.id == requirement_id).with_for_update()
    rows = db.execute(query.execution_options(populate_existing=True)).all()
    reserved = reservations(db, requirement_id)
    for ngo_id, role, active, verified, profile, need in rows:
        yield CandidateInput(
            ngo_id=ngo_id, role=role, is_active=active, is_verified=verified,
            profile=ProfileInput(
                location=Location(latitude=profile.latitude, longitude=profile.longitude),
                max_pickup_distance_km=profile.max_pickup_distance_km,
                pickup_preparation_minutes=profile.pickup_preparation_minutes,
                is_accepting_donations=profile.is_accepting_donations,
            ) if profile else None,
            requirement=RequirementInput(
                requirement_id=need.id, is_active=need.is_active, food_type=need.food_type,
                unit=need.unit, required_quantity=need.required_quantity,
                max_capacity=need.max_capacity,
                reserved_quantity=reserved.get(need.id, 0),
            ) if need else None,
        )


def get_recommendations(db: Session, donation_id: int) -> Ranking | None:
    donation = get_donation(db, donation_id)
    if donation is None:
        return None

    now = datetime.now(UTC)
    try:
        snapshot = donation_input(donation)
    except ValidationError as error:
        raise InvalidDonation("Check donation coordinates, food type, quantity and unit") from error

    try:
        return rank_candidates(snapshot, load_candidates(db), now, settings.matching)
    except MissingPickup as error:
        raise InvalidDonation(str(error)) from error


class MatchConflict(Exception):
    pass


class MatchNotFound(Exception):
    pass


@contextmanager
def match_transaction(db: Session) -> Iterator[None]:
    try:
        yield
        db.commit()
    except DonationExpired as error:
        db.rollback()
        raise MatchConflict(str(error)) from error
    except (IntegrityError, DonationUnavailable, MissingPickup, ValidationError) as error:
        db.rollback()
        raise MatchConflict("Donation or requirement is no longer eligible") from error
    except Exception:
        db.rollback()
        raise


def confirm_match(
    db: Session, donation_id: int, requirement_id: int, admin: User
) -> DonationMatch:
    with match_transaction(db):
        donation = lock_record(db, Donation, donation_id)
        if donation is None:
            raise MatchNotFound("Donation not found")
        if lock_record(db, NgoRequirement, requirement_id) is None:
            raise MatchNotFound("Requirement not found")
        candidates = list(load_candidates(db, requirement_id))
        now = datetime.now(UTC)
        ranking = rank_candidates(donation_input(donation), candidates, now, settings.matching)
        if not ranking.recommendations:
            raise MatchConflict("Selected requirement is no longer eligible")
        best = ranking.recommendations[0]
        match = DonationMatch(
            donation_id=donation_id, active_donation_id=donation_id,
            requirement_id=requirement_id, matched_by_id=admin.id,
            quantity=donation.quantity, status="pending", created_at=now,
            score=best.score, distance_km=best.distance_km,
            score_breakdown=[asdict(item) for item in best.criteria],
            explanation={"summary": best.explanation, "pickup_minutes": best.pickup_minutes},
            algorithm_version=best.algorithm_version,
        )
        db.add(match)
        transition(db, donation, "matched", admin, "Match confirmed", commit=False)
    return match


def release_match(db: Session, match_id: int, admin: User) -> DonationMatch:
    with match_transaction(db):
        donation_id = db.scalar(select(DonationMatch.donation_id).where(DonationMatch.id == match_id))
        if donation_id is None:
            raise MatchNotFound("Match not found")
        donation = lock_record(db, Donation, donation_id)
        match = db.get(DonationMatch, match_id, with_for_update=True, populate_existing=True)
        if match.status != "pending" or donation.status != "matched":
            raise MatchConflict("Only pending matches can be released")
        match.status = "released"
        match.active_donation_id = None
        match.closed_at = datetime.now(UTC)
        transition(db, donation, "available", admin, "Match released", commit=False)
    return match


def match_history(db: Session, donation_id: int) -> list[DonationMatch]:
    if get_donation(db, donation_id) is None:
        raise MatchNotFound("Donation not found")
    return list(db.scalars(
        select(DonationMatch).options(joinedload(DonationMatch.requirement))
        .where(DonationMatch.donation_id == donation_id).order_by(DonationMatch.id)
    ))


def ngo_matches(db: Session, ngo_id: int, match_id: int | None = None) -> list[DonationMatch]:
    query = (
        select(DonationMatch)
        .join(DonationMatch.requirement)
        .where(NgoRequirement.ngo_id == ngo_id)
        .options(joinedload(DonationMatch.donation))
        .order_by(DonationMatch.id.desc())
    )
    if match_id is not None:
        query = query.where(DonationMatch.id == match_id)
    return list(db.scalars(query))


def respond_to_match(
    db: Session, match_id: int, ngo: User, *, accept: bool
) -> DonationMatch:
    with match_transaction(db):
        assignment = db.execute(
            select(DonationMatch.donation_id, DonationMatch.requirement_id)
            .join(DonationMatch.requirement)
            .where(DonationMatch.id == match_id, NgoRequirement.ngo_id == ngo.id)
        ).one_or_none()
        if assignment is None:
            raise MatchNotFound("Match not found")

        donation = lock_record(db, Donation, assignment.donation_id)
        need = lock_record(db, NgoRequirement, assignment.requirement_id)
        match = db.get(DonationMatch, match_id, with_for_update=True, populate_existing=True)
        actor = db.get(User, ngo.id, with_for_update=True, populate_existing=True)
        if (actor.role != "ngo" or not actor.is_verified or not actor.is_active
                or need.ngo_id != actor.id):
            raise MatchNotFound("Match not found")
        if (match.status != "pending" or match.active_donation_id != donation.id
                or donation.status != "matched"):
            raise MatchConflict("Only pending assignments can receive a response")

        now = datetime.now(UTC)
        match.responded_at = now
        if accept:
            if not need.is_active:
                raise MatchConflict("Requirement is no longer active")
            match.status = "accepted"
            transition(db, donation, "accepted", actor, "Match accepted", commit=False)
        else:
            match.status = "declined"
            match.closed_at = now
            match.active_donation_id = None
            transition(db, donation, "available", actor, "Match declined", commit=False)
    return match
