from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from ai.agents import coordinator
from app.core.config import settings
from app.models import Assignment, Donation, DonationMatch
from app.models.donation_audit import DonationAudit
from tests.test_donations import donation_payload
from tests.test_match_confirmation import case
from tests.test_matching_recommendations import preview


def path(did):
    return f"/admin/donations/{did}/briefing"


@pytest.fixture(autouse=True)
def local_mode(monkeypatch):
    monkeypatch.setattr(settings, "bedrock_model_id", "")
    monkeypatch.setattr(settings, "bedrock_region", "")


def test_authorization_and_input(client, user_headers, case):
    admin, ngo, donor, _, did = case
    assert client.post(path(did), json={}).status_code == 401
    for headers in (ngo, donor, user_headers("volunteer")):
        assert client.post(path(did), json={}, headers=headers).status_code == 403
    for invalid in ({"confirm": True}, {"use_bedrock": "true"}, {"prompt": "override"}):
        assert client.post(path(did), json=invalid, headers=admin).status_code == 422
    assert client.post(path(99999), json={}, headers=admin).status_code == 404


@pytest.mark.parametrize("did", [0, -1, 2**63])
def test_invalid_donation_id(client, user_headers, did):
    response = client.post(path(did), json={}, headers=user_headers("admin"))
    assert response.status_code == 422


def test_local_advice_no_writes(client, case, db_session, volunteer_profile):
    admin, _, _, rid, did = case
    donation = db_session.get(Donation, did)
    before = donation.updated_at
    response = client.post(path(did), headers=admin, json={})
    data = response.json()
    assert response.headers["cache-control"] == "no-store"
    assert data["recommendations"][0]["requirement_id"] == rid
    assert data["advisory_only"] and data["summary_status"] == "local"
    assert not data["volunteers"]
    db_session.refresh(donation)
    assert donation.updated_at == before and donation.status == "available"
    for model in (DonationMatch, Assignment):
        assert db_session.scalar(select(func.count()).select_from(model)) == 0
    assert db_session.scalar(select(func.count()).select_from(DonationAudit)) == 1


def test_human_decisions(client, case, volunteer_profile):
    admin, ngo, donor, rid, did = case
    volunteer, payload = volunteer_profile

    def review(key=did):
        response = client.post(path(key), headers=admin, json={})
        assert response.status_code == 200, response.text
        return response.json()

    def match(key):
        result = client.post(f"/admin/donations/{key}/matches", headers=admin,
                             json={"requirement_id": rid})
        assert result.status_code == 201
        assert review(key)["status"] == "matched"
        assert not review(key)["volunteers"]
        mid = result.json()["id"]
        assert client.post(f"/ngo/matches/{mid}/accept", headers=ngo).status_code == 200

    match(did)
    assert [v["id"] for v in review()["volunteers"]] == [payload["volunteer_id"]]
    assert client.post(f"/admin/donations/{did}/assign", headers=admin, json=payload).status_code == 201
    assert review()["status"] == "assigned"
    other = client.post("/donations/", headers=donor, json=donation_payload()).json()["id"]
    match(other)
    assert review(other)["volunteers"] == []
    endpoint = f"/volunteer/assignments/{did}"
    assert client.post(endpoint + "/pickup", headers=volunteer).status_code == 200
    assert review()["status"] == "picked_up"
    assert client.post(endpoint + "/deliver", headers=volunteer).status_code == 200
    assert client.post(path(did), headers=admin, json={}).status_code == 409
    assert len(review(other)["volunteers"]) == 1


def test_no_candidates_and_expiry(client, preview, db_session):
    did, admin = preview
    response = client.post(path(did), headers=admin, json={})
    assert response.json()["recommendations"] == []
    donation = db_session.get(Donation, did)
    donation.latitude = None
    db_session.commit()
    assert client.post(path(did), headers=admin, json={}).status_code == 422
    donation.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    db_session.commit()
    assert client.post(path(did), headers=admin, json={}).status_code == 409


def test_provider_opt_in_privacy_and_fallback(client, case, monkeypatch):
    admin, _, _, rid, did = case
    calls = []

    def summarize(facts, model_id, region):
        calls.append((facts, model_id, region))
        return "Review the eligible match."

    monkeypatch.setattr(coordinator, "summarize", summarize)
    body = {"use_bedrock": True}
    assert client.post(path(did), headers=admin, json=body).json()["summary_status"] == "unavailable"
    monkeypatch.setattr(settings, "bedrock_model_id", "demo")
    monkeypatch.setattr(settings, "bedrock_region", "us-east-1")
    assert client.post(path(did), headers=admin, json={}).json()["summary_status"] == "local"
    assert calls == []
    data = client.post(path(did), headers=admin, json=body).json()
    assert data["summary_status"] == "bedrock"
    assert data["ai_summary"] == "Review the eligible match."
    facts, model, region = calls[0]
    assert (model, region) == ("demo", "us-east-1")
    assert set(facts) == {"status", "review_step", "minutes_until_expiry", "eligible_matches",
                          "available_volunteers", "top_score", "pickup_minutes"}
    assert facts["eligible_matches"] == 1

    def broken(*args):
        raise RuntimeError("private provider detail")

    monkeypatch.setattr(coordinator, "summarize", broken)
    response = client.post(path(did), headers=admin, json=body)
    assert "private provider detail" not in response.text
    assert response.json()["summary_status"] == "unavailable"
    assert response.json()["recommendations"][0]["requirement_id"] == rid


def test_legacy_and_overdue_delivery(client, db_session, preview):
    did, admin = preview
    donation = db_session.get(Donation, did)
    donation.status = "picked_up"
    db_session.commit()
    assert "legacy" in client.post(path(did), headers=admin, json={}).json()["review_step"]
    donation.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db_session.commit()
    result = client.post(path(did), headers=admin, json={}).json()
    assert "overdue delivery" in result["review_step"]
    assert result["minutes_until_expiry"] == 0


@pytest.mark.parametrize("outcome", ["end_turn", "max_tokens", "throttled", "blank"])
def test_strands_offline(monkeypatch, client, case, outcome):
    pytest.importorskip("strands")
    from botocore.client import BaseClient
    from botocore.exceptions import ClientError

    admin, _, _, rid, did = case
    monkeypatch.setattr(settings, "bedrock_model_id", "demo")
    monkeypatch.setattr(settings, "bedrock_region", "us-east-1")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_EC2_METADATA_DISABLED", "true")
    calls = []

    def stub(self, operation_name, api_params):
        calls.append((operation_name, api_params))
        if outcome == "throttled":
            raise ClientError({"Error": {"Code": "ThrottlingException",
                                         "Message": "internal provider error"}}, operation_name)
        text = " " if outcome == "blank" else "Review options."
        return {
            "output": {"message": {"role": "assistant", "content": [{"text": text}]}},
            "stopReason": "max_tokens" if outcome == "max_tokens" else "end_turn",
            "usage": {"inputTokens": 10, "outputTokens": 3, "totalTokens": 13},
            "metrics": {"latencyMs": 5},
        }

    monkeypatch.setattr(BaseClient, "_make_api_call", stub)
    response = client.post(path(did), headers=admin, json={"use_bedrock": True})
    assert response.status_code == 200
    data = response.json()
    assert data["recommendations"][0]["requirement_id"] == rid
    if outcome == "end_turn":
        assert data["summary_status"] == "bedrock"
        assert data["ai_summary"] == "Review options."
    else:
        assert data["summary_status"] == "unavailable"
        assert data["ai_summary"] is None
        assert "internal provider error" not in response.text
    assert len(calls) == 1 and calls[0][0] == "Converse"
    assert "toolConfig" not in calls[0][1]
    prompt = str(calls[0][1]["messages"])
    for field in ("title", "description", "pickup_address"):
        assert donation_payload()[field] not in prompt
