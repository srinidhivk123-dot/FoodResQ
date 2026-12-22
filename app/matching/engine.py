from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from app.matching.config import MatchingConfig
from app.matching.eligibility import Rejection, evaluate_eligibility, validate_donation
from app.matching.scoring import Recommendation, score_candidate
from app.matching.types import CandidateInput, DonationInput


@dataclass(frozen=True)
class RejectedCandidate:
    ngo_id: int
    requirement_id: int | None
    reasons: tuple[Rejection, ...]


@dataclass(frozen=True)
class Ranking:
    recommendations: tuple[Recommendation, ...]
    rejected: tuple[RejectedCandidate, ...]


def rank_candidates(
    donation: DonationInput,
    candidates: Iterable[CandidateInput],
    now: datetime,
    config: MatchingConfig = MatchingConfig(),
) -> Ranking:
    """Evaluate one snapshot per NGO requirement at a common UTC instant."""
    validate_donation(donation, now)
    ranked: list[Recommendation] = []
    rejected: list[RejectedCandidate] = []
    for candidate in candidates:
        result = evaluate_eligibility(donation, candidate, now, config)
        if result.eligible:
            ranked.append(score_candidate(donation, candidate, result, config.weights))
        else:
            requirement = candidate.requirement
            rejected.append(RejectedCandidate(
                candidate.ngo_id,
                requirement.requirement_id if requirement else None,
                result.reasons,
            ))

    ranked.sort(key=lambda item: (
        -item.score, item.pickup_minutes, item.distance_km, item.ngo_id, item.requirement_id
    ))
    rejected.sort(key=lambda item: (item.ngo_id, item.requirement_id or 0))
    return Ranking(tuple(ranked), tuple(rejected))
