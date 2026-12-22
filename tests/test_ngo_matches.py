from datetime import UTC, datetime, timedelta

import pytest

from app.models import Donation, DonationMatch, NgoRequirement, User
from app.services.reservations import reservations
from tests.test_match_confirmation import case


@pytest.fixture
def pending(client, case):
    admin, _, _, rid, did = case
    response = client.post(f"/admin/donations/{did}/matches", headers=admin,
                           json={"requirement_id": rid})
    assert response.status_code == 201
    return response.json()


def test_access(client, user_headers, case, pending):
    admin, ngo, donor, _, did = case
    path = f"/ngo/matches/{pending['id']}"
    detail = client.get(path, headers=ngo).json()
    assert detail["donation"]["id"] == did
    assert "score_breakdown" not in detail
    assert client.get("/ngo/matches", headers=ngo).json() == [detail]
    other = user_headers()
    assert client.get("/ngo/matches", headers=other).json() == []
    assert client.get(path, headers=other).status_code == 404
    for action in ("accept", "decline"):
        endpoint = f"{path}/{action}"
        assert client.post(endpoint, headers=other).status_code == 404
        assert client.post(endpoint).status_code == 401
        for headers in (admin, donor, user_headers("volunteer"), user_headers(verified=False)):
            assert client.post(endpoint, headers=headers).status_code == 403


@pytest.mark.parametrize("field,code", [("is_verified", 403), ("is_active", 401)])
def test_revoked_account(client, db_session, case, pending, field, code):
    setattr(db_session.get(User, pending["ngo_id"]), field, False)
    db_session.commit()
    path = f"/ngo/matches/{pending['id']}/accept"
    assert client.post(path, headers=case[1]).status_code == code


@pytest.mark.parametrize("action", ["accept", "decline"])
def test_response(client, db_session, case, pending, action):
    admin, ngo, donor, rid, did = case
    path = f"/ngo/matches/{pending['id']}"
    result = client.post(f"{path}/{action}", headers=ngo)
    assert result.status_code == 200, result.text
    data = result.json()
    assert data["responded_at"]
    if action == "accept":
        assert data["status"] == data["donation"]["status"] == "accepted"
        assert reservations(db_session) == {rid: 20}
    else:
        assert data["status"] == "declined"
        assert data["donation"] is None and data["closed_at"]
        assert db_session.get(Donation, did).status == "available"
        assert reservations(db_session) == {}
    for retry in ("accept", "decline"):
        assert client.post(f"{path}/{retry}", headers=ngo).status_code == 409
    history = f"/donations/{did}/history"
    entries = client.get(history, headers=admin).json()
    assert len(entries) == 3
    assert entries[-1]["actor_id"] == pending["ngo_id"]
    assert client.get(history, headers=donor).json()[-1]["actor_id"] is None


@pytest.mark.parametrize("accepted", [False, True])
def test_expiry(client, db_session, case, pending, accepted):
    admin, ngo, _, _, did = case
    path = f"/ngo/matches/{pending['id']}/accept"
    if accepted:
        assert client.post(path, headers=ngo).status_code == 200
    db_session.get(Donation, did).expires_at = datetime.now(UTC) - timedelta(seconds=1)
    db_session.commit()
    assert client.post(path, headers=ngo).status_code == 409
    assert client.post("/donations/expire-due", headers=admin).json()["expired_count"] == 1
    match = db_session.get(DonationMatch, pending["id"])
    assert match.status == "expired"
    assert bool(match.responded_at) == accepted
    assert reservations(db_session) == {}


@pytest.mark.parametrize("step", ["release", "assigned", "picked_up"])
def test_expired_match_cannot_return_to_available_or_advance(
    client, db_session, case, pending, step, volunteer_profile
):
    admin, ngo, _, rid, did = case
    mid = pending["id"]
    volunteer, payload = volunteer_profile
    path = f"/admin/donations/{did}/assign"
    if step != "release":
        assert client.post(f"/ngo/matches/{mid}/accept", headers=ngo).status_code == 200
    if step == "picked_up":
        assert client.post(path, headers=admin, json=payload).status_code == 201

    donation = db_session.get(Donation, did)
    previous = donation.status
    donation.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    db_session.commit()
    if step == "release":
        assert client.post(f"/admin/matches/{mid}/release", headers=admin).status_code == 409
    elif step == "assigned":
        assert client.post(path, headers=admin, json=payload).status_code == 409
    else:
        assert client.post(f"/volunteer/assignments/{did}/pickup", headers=volunteer).status_code == 409
    assert db_session.get(Donation, did).status == previous
    assert reservations(db_session) == {rid: 20}
    assert client.post("/donations/expire-due", headers=admin).json()["expired_count"] == 1
    assert reservations(db_session) == {}
    assert len(client.get("/admin/volunteers", headers=admin).json()) == 1


@pytest.mark.parametrize("target", [100, 20, 15])
def test_delivery(client, db_session, case, pending, target, volunteer_profile):
    admin, ngo, _, rid, did = case
    assert client.patch(f"/ngo/requirements/{rid}", headers=ngo,
                        json={"required_quantity": target}).status_code == 200
    path = f"/ngo/matches/{pending['id']}"
    assert client.post(path + "/accept", headers=ngo).status_code == 200
    volunteer, payload = volunteer_profile
    assert client.post(f"/admin/donations/{did}/assign", headers=admin, json=payload).status_code == 201
    for action in ("pickup", "deliver"):
        result = client.post(f"/volunteer/assignments/{did}/{action}", headers=volunteer)
        assert result.status_code == 200
    assert client.get(path, headers=ngo).json()["status"] == "completed"
    assert reservations(db_session) == {}
    need = db_session.get(NgoRequirement, rid)
    assert need.is_active == (target > 20)
    if target > 20:
        assert need.required_quantity == target - 20
