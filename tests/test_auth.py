
import pytest


@pytest.mark.parametrize(
    "role",
    ["donor", "ngo", "volunteer"]
)
def test_user_registration(client, role):
    response = client.post(
        "/auth/register",
        json={
            "name": "Test User",
            "email": f"{role}@example.com",
            "password": "TestPass123",
            "role": role
        }
    )

    assert response.status_code == 201

    data = response.json()

    assert data["name"] == "Test User"
    assert data["email"] == f"{role}@example.com"
    assert data["role"] == role
    assert data["is_active"] is True
    assert "hashed_password" not in data
    assert "password" not in data

    if role == "ngo":
        assert data["is_verified"] is False
    else:
        assert data["is_verified"] is True


def test_duplicate_email_registration(client):
    user_data = {
        "name": "Test User",
        "email": "duplicate@example.com",
        "password": "TestPass123",
        "role": "donor"
    }

    first_response = client.post(
        "/auth/register",
        json=user_data
    )

    second_response = client.post(
        "/auth/register",
        json=user_data
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409


def test_registration_rejects_admin_role(client):
    response = client.post(
        "/auth/register",
        json={
            "name": "Admin User",
            "email": "admin@example.com",
            "password": "AdminPass123",
            "role": "admin"
        }
    )

    assert response.status_code == 422


def test_login_with_correct_credentials(client):
    client.post(
        "/auth/register",
        json={
            "name": "Login User",
            "email": "login@example.com",
            "password": "TestPass123",
            "role": "donor"
        }
    )

    response = client.post(
        "/auth/login",
        json={
            "email": "login@example.com",
            "password": "TestPass123"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["access_token"]
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "login@example.com"


def test_login_with_wrong_password(client):
    client.post(
        "/auth/register",
        json={
            "name": "Login User",
            "email": "wrongpass@example.com",
            "password": "TestPass123",
            "role": "donor"
        }
    )

    response = client.post(
        "/auth/login",
        json={
            "email": "wrongpass@example.com",
            "password": "WrongPass123"
        }
    )

    assert response.status_code == 401


def test_login_with_unknown_email(client):
    response = client.post(
        "/auth/login",
        json={
            "email": "unknown@example.com",
            "password": "TestPass123"
        }
    )

    assert response.status_code == 401


def test_get_profile_with_valid_token(client):
    client.post(
        "/auth/register",
        json={
            "name": "Profile User",
            "email": "profile@example.com",
            "password": "TestPass123",
            "role": "donor"
        }
    )

    login_response = client.post(
        "/auth/login",
        json={
            "email": "profile@example.com",
            "password": "TestPass123"
        }
    )

    token = login_response.json()["access_token"]

    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    assert response.json()["email"] == "profile@example.com"


def test_get_profile_without_token(client):
    response = client.get("/auth/me")

    assert response.status_code == 401


def test_get_profile_with_invalid_token(client):
    response = client.get(
        "/auth/me",
        headers={"Authorization": "Bearer invalid.token.value"}
    )

    assert response.status_code == 401
