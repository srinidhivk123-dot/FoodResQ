
from app.core.security import hash_password
from app.models.user import User


def register_ngo(client, email="ngo@example.com"):
    return client.post(
        "/auth/register",
        json={
            "name": "Test NGO",
            "email": email,
            "password": "TestPass123",
            "role": "ngo"
        }
    )


def create_admin(db_session):
    admin = User(
        name="Admin User",
        email="admin@example.com",
        hashed_password=hash_password("test-password"),
        role="admin",
        is_active=True,
        is_verified=True
    )

    db_session.add(admin)
    db_session.commit()
    db_session.refresh(admin)

    return admin


def get_auth_headers(client, email, password):
    response = client.post(
        "/auth/login",
        json={
            "email": email,
            "password": password
        }
    )

    assert response.status_code == 200, response.json()

    token = response.json()["access_token"]

    return {"Authorization": f"Bearer {token}"}


def test_admin_can_verify_ngo(client, db_session):
    create_admin(db_session)

    register_response = register_ngo(client)
    assert register_response.status_code == 201

    ngo_id = register_response.json()["id"]

    headers = get_auth_headers(
        client,
        "admin@example.com",
        "test-password"
    )

    response = client.patch(
        f"/admin/users/{ngo_id}/verify",
        headers=headers
    )

    assert response.status_code == 200
    assert response.json()["is_verified"] is True


def test_donor_cannot_verify_ngo(client):
    register_response = register_ngo(client)
    ngo_id = register_response.json()["id"]

    client.post(
        "/auth/register",
        json={
            "name": "Test Donor",
            "email": "donor@example.com",
            "password": "TestPass123",
            "role": "donor"
        }
    )

    headers = get_auth_headers(
        client,
        "donor@example.com",
        "TestPass123"
    )

    response = client.patch(
        f"/admin/users/{ngo_id}/verify",
        headers=headers
    )

    assert response.status_code == 403


def test_unauthenticated_user_cannot_verify_ngo(client):
    register_ngo(client)

    response = client.patch("/admin/users/1/verify")

    assert response.status_code == 401


def test_admin_cannot_verify_non_ngo(client, db_session):
    create_admin(db_session)

    donor_response = client.post(
        "/auth/register",
        json={
            "name": "Test Donor",
            "email": "donor@example.com",
            "password": "TestPass123",
            "role": "donor"
        }
    )

    donor_id = donor_response.json()["id"]

    headers = get_auth_headers(
        client,
        "admin@example.com",
        "test-password"
    )

    response = client.patch(
        f"/admin/users/{donor_id}/verify",
        headers=headers
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Only NGO accounts can be verified"


def test_admin_cannot_verify_already_verified_ngo(client, db_session):
    create_admin(db_session)

    register_response = register_ngo(
        client,
        email="verified@example.com"
    )

    ngo_id = register_response.json()["id"]

    ngo = db_session.get(User, ngo_id)
    ngo.is_verified = True
    db_session.commit()

    headers = get_auth_headers(
        client,
        "admin@example.com",
        "test-password"
    )

    response = client.patch(
        f"/admin/users/{ngo_id}/verify",
        headers=headers
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "NGO account is already verified"


def test_admin_verify_nonexistent_user(client, db_session):
    create_admin(db_session)

    headers = get_auth_headers(
        client,
        "admin@example.com",
        "test-password"
    )

    response = client.patch(
        "/admin/users/999/verify",
        headers=headers
    )

    assert response.status_code == 404
