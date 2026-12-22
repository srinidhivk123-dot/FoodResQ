import pytest
from datetime import datetime, timedelta, timezone

from app.models.donation import Donation
from app.models.user import User
from app.services.donation import transition, get_donation_history


def register_and_login(client, role="donor", email=None):
    email = email or f"{role}@example.com"

    response = client.post(
        "/auth/register",
        json={
            "name": "Test Donor",
            "email": email,
            "password": "test-password-123",
            "role": role
        }
    )
    assert response.status_code == 201

    response = client.post(
        "/auth/login",
        json={
            "email": email,
            "password": "test-password-123"
        }
    )
    assert response.status_code == 200

    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def donation_payload():
    now = datetime.now(timezone.utc)

    return {
        "title": "Fresh vegetable meals",
        "description": "Freshly prepared meals",
        "quantity": 20,
        "unit": "meals",
        "food_type": "vegetarian",
        "prepared_at": now.isoformat(),
        "expires_at": (now + timedelta(hours=5)).isoformat(),
        "pickup_address": "123 Main Street, Chennai",
        "latitude": 13.0827,
        "longitude": 80.2707
    }


def test_donor_can_create_donation(client):
    headers = register_and_login(client)

    response = client.post(
        "/donations/",
        json=donation_payload(),
        headers=headers
    )

    assert response.status_code == 201
    assert response.json()["status"] == "available"
    assert response.json()["title"] == "Fresh vegetable meals"


def test_donor_can_list_own_donations(client):
    headers = register_and_login(client)

    client.post(
        "/donations/",
        json=donation_payload(),
        headers=headers
    )

    response = client.get("/donations/", headers=headers)

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_donor_can_update_available_donation(client):
    headers = register_and_login(client)

    created = client.post(
        "/donations/",
        json=donation_payload(),
        headers=headers
    )

    donation_id = created.json()["id"]

    response = client.patch(
        f"/donations/{donation_id}",
        json={"quantity": 35},
        headers=headers
    )

    assert response.status_code == 200
    assert response.json()["quantity"] == 35


def test_donor_can_cancel_own_donation(client):
    headers = register_and_login(client)

    created = client.post(
        "/donations/",
        json=donation_payload(),
        headers=headers
    )

    donation_id = created.json()["id"]

    response = client.post(
        f"/donations/{donation_id}/transition",
        json={
            "new_status": "cancelled",
            "reason": "Food is no longer available"
        },
        headers=headers
    )

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"


def test_donation_history_records_status_changes(client):
    headers = register_and_login(client)

    created = client.post(
        "/donations/",
        json=donation_payload(),
        headers=headers
    )

    donation_id = created.json()["id"]

    client.post(
        f"/donations/{donation_id}/transition",
        json={"new_status": "cancelled"},
        headers=headers
    )

    response = client.get(
        f"/donations/{donation_id}/history",
        headers=headers
    )

    assert response.status_code == 200
    assert len(response.json()) == 2
    assert response.json()[0]["new_status"] == "available"
    assert response.json()[1]["previous_status"] == "available"
    assert response.json()[1]["new_status"] == "cancelled"


def test_donor_cannot_access_another_donors_donation(client):
    donor_one = register_and_login(client)

    created = client.post(
        "/donations/",
        json=donation_payload(),
        headers=donor_one
    )

    donation_id = created.json()["id"]

    donor_two = register_and_login(
    client,
    email="donor2@example.com"
)
    response = client.get(
        f"/donations/{donation_id}",
        headers=donor_two
    )

    assert response.status_code == 403


def test_donor_cannot_make_illegal_transition(client):
    headers = register_and_login(client)

    created = client.post(
        "/donations/",
        json=donation_payload(),
        headers=headers
    )

    donation_id = created.json()["id"]

    response = client.post(
        f"/donations/{donation_id}/transition",
        json={"new_status": "delivered"},
        headers=headers
    )

    assert response.status_code == 403


def test_donation_cannot_be_created_with_expired_time(client):
    headers = register_and_login(client)

    payload = donation_payload()
    payload["expires_at"] = (
        datetime.now(timezone.utc) - timedelta(hours=1)
    ).isoformat()

    response = client.post(
        "/donations/",
        json=payload,
        headers=headers
    )

    assert response.status_code == 422

def test_patch_rejects_null_title(client):
    headers = register_and_login(client)

    created = client.post(
        "/donations/",
        json=donation_payload(),
        headers=headers
    )
    donation_id = created.json()["id"]

    response = client.patch(
        f"/donations/{donation_id}",
        json={"title": None},
        headers=headers
    )

    assert response.status_code == 422


def test_patch_rejects_null_quantity(client):
    headers = register_and_login(client)

    created = client.post(
        "/donations/",
        json=donation_payload(),
        headers=headers
    )
    donation_id = created.json()["id"]

    response = client.patch(
        f"/donations/{donation_id}",
        json={"quantity": None},
        headers=headers
    )

    assert response.status_code == 422


def test_patch_allows_null_description(client):
    headers = register_and_login(client)

    created = client.post(
        "/donations/",
        json=donation_payload(),
        headers=headers
    )
    donation_id = created.json()["id"]

    response = client.patch(
        f"/donations/{donation_id}",
        json={"description": None},
        headers=headers
    )

    assert response.status_code == 200
    assert response.json()["description"] is None


def test_patch_rejects_empty_request(client):
    headers = register_and_login(client)

    created = client.post(
        "/donations/",
        json=donation_payload(),
        headers=headers
    )
    donation_id = created.json()["id"]

    response = client.patch(
        f"/donations/{donation_id}",
        json={},
        headers=headers
    )

    assert response.status_code == 422


def test_patch_rejects_expiry_before_preparation(client):
    headers = register_and_login(client)

    payload = donation_payload()

    created = client.post(
        "/donations/",
        json=payload,
        headers=headers
    )
    donation_id = created.json()["id"]

    prepared_at = datetime.fromisoformat(payload["prepared_at"])
    invalid_expiry = (prepared_at - timedelta(minutes=10)).isoformat()

    response = client.patch(
        f"/donations/{donation_id}",
        json={"expires_at": invalid_expiry},
        headers=headers
    )

    assert response.status_code == 422

def test_complete_donation_lifecycle(client, db_session):
    headers = register_and_login(client)

    created = client.post(
        "/donations/",
        json=donation_payload(),
        headers=headers
    )

    assert created.status_code == 201
    donation_id = created.json()["id"]

    donation = db_session.get(Donation, donation_id)
    actor = db_session.query(User).filter(
        User.email == "donor@example.com"
    ).first()

    lifecycle = [
        "matched",
        "accepted",
        "assigned",
        "picked_up",
        "delivered"
    ]

    for status in lifecycle:
        result = transition(
            db=db_session,
            donation=donation,
            new_status=status,
            actor=actor,
            reason=f"Test transition to {status}"
        )
        assert result.status == status

    history = get_donation_history(db_session, donation_id)

    assert len(history) == 6
    assert history[0].previous_status is None
    assert history[0].new_status == "available"

    assert history[-1].previous_status == "picked_up"
    assert history[-1].new_status == "delivered"
    assert history[-1].actor_id == actor.id
    assert history[-1].reason == "Test transition to delivered"


def test_matched_donation_can_return_to_available(client, db_session):
    headers = register_and_login(client)

    created = client.post(
        "/donations/",
        json=donation_payload(),
        headers=headers
    )

    donation_id = created.json()["id"]

    donation = db_session.get(Donation, donation_id)
    actor = db_session.query(User).filter(
        User.email == "donor@example.com"
    ).first()

    transition(
        db_session,
        donation,
        "matched",
        actor,
        "Matched for testing"
    )

    result = transition(
        db_session,
        donation,
        "available",
        actor,
        "NGO rejected the match"
    )

    assert result.status == "available"

    history = get_donation_history(db_session, donation_id)

    assert history[-1].previous_status == "matched"
    assert history[-1].new_status == "available"
    assert history[-1].reason == "NGO rejected the match"


def test_expired_donation_cannot_transition_again(client, db_session):
    headers = register_and_login(client)

    created = client.post(
        "/donations/",
        json=donation_payload(),
        headers=headers
    )

    donation_id = created.json()["id"]

    donation = db_session.get(Donation, donation_id)
    actor = db_session.query(User).filter(
        User.email == "donor@example.com"
    ).first()

    # Move expiry into the past for testing.
    donation.expires_at = datetime.now(timezone.utc) - timedelta(hours=1)
    db_session.commit()

    result = transition(
        db_session,
        donation,
        "expired",
        actor,
        "Test expiry"
    )

    assert result.status == "expired"

    with pytest.raises(ValueError):
        transition(
            db_session,
            donation,
            "available",
            actor,
            "Attempt to reactivate expired donation"
        )

    history = get_donation_history(db_session, donation_id)

    assert history[-1].previous_status == "available"
    assert history[-1].new_status == "expired"
    assert history[-1].actor_id == actor.id

def test_expire_due_donations_processes_multiple_donations(client, db_session):
    from app.services.donation import expire_due_donations

    headers = register_and_login(client)

    # Create two donations.
    first = client.post(
        "/donations/",
        json=donation_payload(),
        headers=headers
    )

    second = client.post(
        "/donations/",
        json=donation_payload(),
        headers=headers
    )

    assert first.status_code == 201
    assert second.status_code == 201

    first_donation = db_session.get(Donation, first.json()["id"])
    second_donation = db_session.get(Donation, second.json()["id"])

    # Make both donations due for expiry.
    past_time = datetime.now(timezone.utc) - timedelta(hours=1)

    first_donation.expires_at = past_time
    second_donation.expires_at = past_time
    db_session.commit()

    admin = User(
        name="Test Admin",
        email="admin@example.com",
        hashed_password="test-hash",
        role="admin",
        is_active=True,
        is_verified=True
    )

    db_session.add(admin)
    db_session.commit()
    db_session.refresh(admin)

    expired_count = expire_due_donations(db_session, admin)

    assert expired_count == 2
    assert first_donation.status == "expired"
    assert second_donation.status == "expired"

    first_history = get_donation_history(
        db_session, first_donation.id
    )
    second_history = get_donation_history(
        db_session, second_donation.id
    )

    assert first_history[-1].new_status == "expired"
    assert second_history[-1].new_status == "expired"
    assert first_history[-1].actor_id == admin.id
    assert second_history[-1].actor_id == admin.id

def test_only_admin_can_trigger_expiry(client):
    donor_headers = register_and_login(client)

    response = client.post(
        "/donations/expire-due",
        headers=donor_headers
    )

    assert response.status_code == 403


def test_unverified_ngo_cannot_list_donations(client):
    ngo_headers = register_and_login(
        client,
        role="ngo"
    )

    response = client.get(
        "/donations/",
        headers=ngo_headers
    )

    assert response.status_code == 403


def test_verified_ngo_can_list_available_donations(client, db_session):
    donor_headers = register_and_login(client)

    created = client.post(
        "/donations/",
        json=donation_payload(),
        headers=donor_headers
    )

    assert created.status_code == 201

    ngo_headers = register_and_login(
        client,
        role="ngo"
    )

    ngo = db_session.query(User).filter(
        User.email == "ngo@example.com"
    ).first()

    ngo.is_verified = True
    db_session.commit()

    response = client.get(
        "/donations/",
        headers=ngo_headers
    )

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_verified_ngo_cannot_accept_via_generic_transition(
    client,
    db_session
):
    donor_headers = register_and_login(client)

    created = client.post(
        "/donations/",
        json=donation_payload(),
        headers=donor_headers
    )

    donation_id = created.json()["id"]

    ngo_headers = register_and_login(
        client,
        role="ngo"
    )

    ngo = db_session.query(User).filter(
        User.email == "ngo@example.com"
    ).first()

    ngo.is_verified = True
    db_session.commit()

    response = client.post(
        f"/donations/{donation_id}/transition",
        json={"new_status": "accepted"},
        headers=ngo_headers
    )

    assert response.status_code == 403


def test_volunteer_cannot_create_donation(client):
    volunteer_headers = register_and_login(
        client,
        role="volunteer"
    )

    response = client.post(
        "/donations/",
        json=donation_payload(),
        headers=volunteer_headers
    )

    assert response.status_code == 403
