import pytest

from app.models import Donation, User
from app.services.donation import get_donation_history
from tests.test_donations import donation_payload
from tests.test_match_confirmation import case


def accept(client, case, did):
    admin, ngo, _, rid, _ = case
    match = client.post(f"/admin/donations/{did}/matches", headers=admin,
                        json={"requirement_id": rid})
    assert match.status_code == 201, match.text
    mid = match.json()["id"]
    assert client.post(f"/ngo/matches/{mid}/accept", headers=ngo).status_code == 200


def test_volunteer_flow(client, db_session, case, volunteer_profile, user_headers):
    admin, ngo, donor, _, did = case
    volunteer, payload = volunteer_profile
    other = user_headers("volunteer")
    assign = f"/admin/donations/{did}/assign"
    path = f"/volunteer/assignments/{did}"
    assert client.post(assign, headers=admin, json=payload).status_code == 409
    accept(client, case, did)
    for headers in (ngo, donor, volunteer):
        assert client.post(assign, headers=headers, json=payload).status_code == 403
        assert client.get("/admin/volunteers", headers=headers).status_code == 403
    generic = f"/donations/{did}/transition"
    assert client.post(generic, headers=admin, json={"new_status": "assigned"}).status_code == 403
    response = client.post(assign, headers=admin, json=payload)
    assert response.status_code == 201, response.text
    assert response.json()["pickup_address"] == donation_payload()["pickup_address"]
    assert response.json()["dropoff_latitude"] is not None
    assert client.post(assign, headers=admin, json=payload).status_code == 409
    assert client.get("/admin/volunteers", headers=admin).json() == []
    assert client.get("/volunteer/assignments", headers=other).json() == []
    assert client.get("/volunteer/assignments", headers=volunteer).json() == [response.json()]
    assert client.post(path + "/deliver", headers=volunteer).status_code == 409
    for action, status in (("pickup", "picked_up"), ("deliver", "delivered")):
        endpoint = f"{path}/{action}"
        assert client.post(endpoint, headers=other).status_code == 404
        assert client.post(endpoint, headers=admin).status_code == 403
        assert client.post(generic, headers=admin, json={"new_status": status}).status_code == 400
        result = client.post(endpoint, headers=volunteer)
        assert result.json()["status"] == status
        assert client.post(endpoint, headers=volunteer).status_code == 409
    assert result.json()["pickup_address"] is None
    assert result.json()["dropoff_longitude"] is None
    assert len(client.get("/admin/volunteers", headers=admin).json()) == 1
    history = get_donation_history(db_session, did)
    assert [row.actor_id for row in history[-2:]] == [payload["volunteer_id"]] * 2


def test_busy_then_cancel(client, db_session, case, volunteer_profile):
    admin, _, donor, _, did = case
    volunteer, data = volunteer_profile
    other = client.post("/donations/", headers=donor, json=donation_payload()).json()["id"]
    for key in (did, other):
        accept(client, case, key)
    path = f"/admin/donations/{other}/assign"
    assert client.post(f"/admin/donations/{did}/assign", headers=admin, json=data).status_code == 201
    assert client.post(path, headers=admin, json=data).status_code == 409
    assert db_session.get(Donation, other).status == "accepted"
    assert client.post(f"/donations/{did}/transition", headers=donor,
                       json={"new_status": "cancelled"}).status_code == 200
    assert client.post(f"/volunteer/assignments/{did}/pickup", headers=volunteer).status_code == 409
    assert client.post(path, headers=admin, json=data).status_code == 201


@pytest.mark.parametrize("disabled", [True, False])
def test_unavailable(client, case, volunteer_profile, db_session, disabled):
    admin, ngo, _, _, did = case
    volunteer, data = volunteer_profile
    accept(client, case, did)
    profile = "/volunteer/profile"
    assert client.get(profile, headers=ngo).status_code == 403
    assert client.get(profile, headers=volunteer).json()["id"] == data["volunteer_id"]
    assert client.put(profile, headers=volunteer,
                      json={"transport": "  ", "available": True}).status_code == 422
    if disabled:
        db_session.get(User, data["volunteer_id"]).is_active = False
        db_session.commit()
    else:
        assert client.put(profile, headers=volunteer,
                          json={"transport": "car", "available": False}).status_code == 200
    assert client.get("/admin/volunteers", headers=admin).json() == []
    assert client.post(f"/admin/donations/{did}/assign", headers=admin, json=data).status_code == 409
