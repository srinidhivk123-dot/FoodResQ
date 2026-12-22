import pytest

from app.matching.config import MatchingConfig, MatchingWeights
from app.matching.eligibility import Rejection
from app.matching.engine import rank_candidates
from app.matching.types import DonationInput
from tests.matching_data import DONATION, NEED, NOW, PROFILE, candidate


def test_quantity_fit_can_outweigh_distance():
    near = candidate(ngo_id=1, requirement=NEED | {"required_quantity": 3})
    far = candidate(ngo_id=2, profile=PROFILE | {
        "location": {"latitude": 0, "longitude": 0.01}
    })
    donation = DonationInput(**DONATION)
    ranking = rank_candidates(donation, [near, far], NOW)
    assert [r.ngo_id for r in ranking.recommendations] == [2, 1]
    assert ranking == rank_candidates(donation, [far, near], NOW)
    config = MatchingConfig(weights=MatchingWeights(
        distance=1, food=0, quantity=0, capacity=0, expiry=0
    ))
    nearest = rank_candidates(donation, [near, far], NOW, config)
    assert [r.ngo_id for r in nearest.recommendations] == [1, 2]


def test_tie_breaking():
    config = MatchingConfig(weights=MatchingWeights(
        distance=0, food=1, quantity=0, capacity=0, expiry=0
    ))
    slow = candidate(ngo_id=1, profile=PROFILE | {"pickup_preparation_minutes": 10})
    inputs = [slow, candidate(ngo_id=3), candidate(ngo_id=2)]
    result = rank_candidates(DonationInput(**DONATION), inputs, NOW, config)
    assert [r.ngo_id for r in result.recommendations] == [2, 3, 1]


def test_rejections_are_unscored():
    inputs = [candidate(is_verified=False), candidate(ngo_id=1, requirement=None)]
    result = rank_candidates(DonationInput(**DONATION), inputs, NOW)
    assert not result.recommendations
    assert [r.reasons for r in result.rejected] == [
        (Rejection.NO_REQUIREMENT,), (Rejection.UNVERIFIED,)
    ]


def test_empty_input_still_checks_expiry():
    assert not rank_candidates(DonationInput(**DONATION), [], NOW).recommendations
    with pytest.raises(ValueError, match="expired"):
        rank_candidates(DonationInput(**(DONATION | {"expires_at": NOW})), [], NOW)
