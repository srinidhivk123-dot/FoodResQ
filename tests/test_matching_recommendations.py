from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.models.donation import Donation
from app.models.donation_audit import DonationAudit
from tests.test_donations import donation_payload


@pytest.fixture
def preview(client, user_headers):
    payload = donation_payload()
    result = client.post("/donations/", headers=user_headers("donor"), json=payload)
    assert result.status_code == 201
    return result.json()["id"], user_headers("admin")


def url(donation_id):
    return f"/admin/donations/{donation_id}/recommendations"


def setup_ngo(client, headers, quantity):
    profile = dict(latitude=13.0827, longitude=80.2707, max_pickup_distance_km=15,
                   pickup_preparation_minutes=10, is_accepting_donations=True)
    assert client.post("/ngo/profile", headers=headers, json=profile).status_code == 201
    need = dict(food_type="vegetarian", required_quantity=quantity,
                max_capacity=50, unit="Meals")
    result = client.post("/ngo/requirements", headers=headers, json=need)
    assert result.status_code == 201
    return result.json()


def test_ranked_preview_is_read_only(client, db_session, user_headers, preview):
    donation_id, admin = preview
    first = setup_ngo(client, user_headers(), 5)
    second = setup_ngo(client, user_headers(), 20)
    before = db_session.get(Donation, donation_id).updated_at
    response = client.get(url(donation_id), headers=admin)
    assert response.status_code == 200
    data = response.json()
    assert not data["rejected"]
    best, other = data["recommendations"]
    assert best["ngo_id"] == second["ngo_id"]
    assert best["requirement_id"] == second["id"]
    assert other["ngo_id"] == first["ngo_id"]
    assert best["score"] > other["score"]
    assert best["distance_km"] == 0
    assert "vegetarian" in best["explanation"]
    assert len(best["criteria"]) == 5
    assert sum(c["contribution"] for c in best["criteria"]) == pytest.approx(best["score"])
    assert not {"email", "latitude", "longitude", "hashed_password"} & best.keys()
    db_session.expire_all()
    donation = db_session.get(Donation, donation_id)
    assert donation.status == "available"
    assert donation.updated_at == before
    assert len(db_session.scalars(select(DonationAudit)).all()) == 1


def test_no_eligible_accounts(client, user_headers, preview):
    donation_id, admin = preview
    user_headers(active=False)
    user_headers(verified=False)
    response = client.get(url(donation_id), headers=admin)
    assert response.json() == {"recommendations": [], "rejected": []}


def test_rejection_diagnostics(client, user_headers, preview):
    donation_id, admin = preview
    user_headers()
    headers = user_headers()
    need = setup_ngo(client, headers, 20)
    client.patch(f"/ngo/requirements/{need['id']}", headers=headers, json={"max_capacity": 10})
    data = client.get(url(donation_id), headers=admin).json()
    assert data["recommendations"] == []
    missing, full = data["rejected"]
    assert "missing_profile" in missing["reasons"]
    assert full["reasons"] == ["insufficient_capacity"]


def test_admin_only(client, user_headers):
    assert client.get(url(999)).status_code == 401
    for role in ("ngo", "donor", "volunteer"):
        assert client.get(url(999), headers=user_headers(role)).status_code == 403
    assert client.get(url(999), headers=user_headers("admin")).status_code == 404


@pytest.mark.parametrize("field,value,status", [
    ("status", "matched", 409),
    ("expires_at", datetime.now(UTC) - timedelta(minutes=1), 409),
    ("longitude", None, 422),
    ("latitude", None, 422),
    ("unit", " ", 422),
])
def test_invalid_donation(client, db_session, preview, field, value, status):
    donation_id, admin = preview
    setattr(db_session.get(Donation, donation_id), field, value)
    db_session.commit()
    assert client.get(url(donation_id), headers=admin).status_code == status
