from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.models import Donation, DonationMatch
from app.models.donation_audit import DonationAudit
from app.services import matching
from tests.test_donations import donation_payload
from tests.test_matching_recommendations import setup_ngo


@pytest.fixture
def case(client, user_headers):
    admin = user_headers("admin")
    ngo = user_headers()
    donor = user_headers("donor")
    need = setup_ngo(client, ngo, 100)
    donation = client.post("/donations/", headers=donor, json=donation_payload()).json()
    return admin, ngo, donor, need["id"], donation["id"]


def test_confirm_release_and_rematch(client, db_session, case):
    admin, ngo, donor, rid, did = case
    path = f"/admin/donations/{did}/matches"
    data = {"requirement_id": rid}
    assert client.post(path, headers=admin, json=dict(data, score=100)).status_code == 422
    for headers in (ngo, donor):
        assert client.post(path, headers=headers, json=data).status_code == 403
        assert client.get(path, headers=headers).status_code == 403
    result = client.post(path, headers=admin, json=data)
    assert result.status_code == 201, result.text
    match = result.json()
    assert match["status"] == "pending"
    assert len(match["score_breakdown"]) == 5
    assert db_session.get(Donation, did).status == "matched"
    assert client.post(path, headers=admin, json=data).status_code == 409
    assert client.patch(f"/ngo/requirements/{rid}", headers=ngo,
                        json={"max_capacity": 19}).status_code == 409
    release = f"/admin/matches/{match['id']}/release"
    assert client.post(release, headers=ngo).status_code == 403
    assert client.post(release, headers=admin).json()["status"] == "released"
    assert client.post(release, headers=admin).status_code == 409
    assert db_session.get(Donation, did).status == "available"
    assert client.post(path, headers=admin, json=data).status_code == 201
    history = client.get(path, headers=admin).json()
    assert [m["status"] for m in history] == ["released", "pending"]
    assert history[0]["score"] == match["score"]
    assert list(db_session.scalars(select(DonationAudit.new_status).order_by(DonationAudit.id))) == [
        "available", "matched", "available", "matched"
    ]


def test_stale_and_expired(client, db_session, case):
    admin, ngo, _, rid, did = case
    path = f"/admin/donations/{did}/matches"
    data = {"requirement_id": rid}
    assert client.post(path, headers=admin, json={"requirement_id": 999}).status_code == 404
    client.patch("/ngo/profile", headers=ngo, json={"is_accepting_donations": False})
    assert client.post(path, headers=admin, json=data).status_code == 409
    client.patch("/ngo/profile", headers=ngo, json={"is_accepting_donations": True})
    db_session.get(Donation, did).expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db_session.commit()
    assert client.post(path, headers=admin, json=data).status_code == 409
    assert client.get(path, headers=admin).json() == []


def test_reservation_and_cancel(client, case):
    admin, ngo, donor, rid, did = case
    client.patch(f"/ngo/requirements/{rid}", headers=ngo, json={"max_capacity": 30})
    other = client.post("/donations/", headers=donor, json=donation_payload()).json()["id"]
    data = {"requirement_id": rid}
    path = f"/admin/donations/{other}"
    for status in ("matched", "accepted"):
        assert client.post(f"/donations/{did}/transition", headers=admin,
                           json={"new_status": status}).status_code == 403
    assert client.post(f"/admin/donations/{did}/matches", headers=admin, json=data).status_code == 201
    assert not client.get(path + "/recommendations", headers=admin).json()["recommendations"]
    assert client.post(path + "/matches", headers=admin, json=data).status_code == 409
    assert client.post(f"/donations/{did}/transition", headers=donor,
                       json={"new_status": "cancelled"}).status_code == 200
    assert client.post(path + "/matches", headers=admin, json=data).status_code == 201


def test_rollback_after_flush(client, db_session, case, monkeypatch):
    admin, _, _, rid, did = case
    original = matching.transition

    def fail(*args, **kwargs):
        original(*args, **kwargs)
        raise RuntimeError("after flush")

    monkeypatch.setattr(matching, "transition", fail)
    with pytest.raises(RuntimeError, match="after flush"):
        client.post(f"/admin/donations/{did}/matches", headers=admin, json={"requirement_id": rid})
    assert db_session.get(Donation, did).status == "available"
    assert db_session.scalar(select(DonationMatch)) is None
    assert len(db_session.scalars(select(DonationAudit)).all()) == 1
