import pytest
from pydantic import ValidationError

from app.matching.config import MatchingConfig, MatchingWeights
from app.matching.eligibility import evaluate_eligibility
from app.matching.engine import rank_candidates
from app.matching.scoring import score_candidate
from app.matching.types import DonationInput
from tests.matching_data import DONATION, NEED, NOW, candidate


def test_default_breakdown_and_explanation():
    donation = DonationInput(**DONATION)
    result = rank_candidates(donation, [candidate()], NOW).recommendations[0]
    assert [c.score for c in result.criteria] == [100, 100, 87.5, 50, 75]
    assert [c.weight for c in result.criteria] == [30, 15, 25, 15, 15]
    assert [c.contribution for c in result.criteria] == [30, 15, 21.875, 7.5, 11.25]
    assert result.score == 85.625
    assert result.algorithm_version == "weighted-v1"
    assert "accepts vegetarian" in result.explanation
    assert "remaining need of 7 kg" in result.explanation
    assert "0 kg of spare capacity" in result.explanation
    assert all(c.reason in result.explanation for c in result.criteria)


def test_relative_weights():
    config = MatchingConfig(weights=MatchingWeights(
        distance=0, food=0, quantity=1, capacity=3, expiry=0
    ))
    result = rank_candidates(DonationInput(**DONATION), [candidate()], NOW, config)
    assert result.recommendations[0].score == 59.375


@pytest.mark.parametrize("quantity", [0.01, 1, 5, 8, 10, 1000])
def test_score_bounds(quantity):
    ngo = candidate(requirement=NEED | {"max_capacity": 1100})
    donation = DonationInput(**(DONATION | {"quantity": quantity}))
    result = rank_candidates(donation, [ngo], NOW).recommendations[0]
    assert 0 <= result.score <= 100
    assert all(0 <= c.score <= 100 for c in result.criteria)


@pytest.mark.parametrize("values", [
    dict(distance=0, food=0, quantity=0, capacity=0, expiry=0),
    dict(distance=-1), dict(food=float("nan")), dict(expiry=float("inf")),
    dict(unknown=1),
])
def test_invalid_weights(values):
    with pytest.raises(ValidationError):
        MatchingWeights(**values)


def test_cannot_score_rejection():
    donation = DonationInput(**DONATION)
    ngo = candidate(is_verified=False)
    with pytest.raises(ValueError, match="eligible"):
        score_candidate(donation, ngo, evaluate_eligibility(donation, ngo, NOW), MatchingWeights())
