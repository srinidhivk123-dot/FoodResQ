
import pytest
from fastapi import HTTPException

from app.dependencies.auth import require_roles, require_verified_ngo
from app.models.user import User


def create_user(role, is_verified=True):
    return User(
        id=1,
        name="Test User",
        email=f"{role}@example.com",
        hashed_password="test-hash",
        role=role,
        is_active=True,
        is_verified=is_verified
    )


@pytest.mark.parametrize(
    "role",
    ["donor", "ngo", "volunteer", "admin"]
)
def test_require_roles_allows_permitted_role(role):
    checker = require_roles(role)

    user = create_user(role)

    assert checker(current_user=user) == user


def test_require_roles_rejects_unpermitted_role():
    checker = require_roles("admin")
    user = create_user("donor")

    with pytest.raises(HTTPException) as error:
        checker(current_user=user)

    assert error.value.status_code == 403


def test_verified_ngo_is_allowed():
    user = create_user("ngo", is_verified=True)

    assert require_verified_ngo(current_user=user) == user


def test_unverified_ngo_is_rejected():
    user = create_user("ngo", is_verified=False)

    with pytest.raises(HTTPException) as error:
        require_verified_ngo(current_user=user)

    assert error.value.status_code == 403
    assert "awaiting admin verification" in error.value.detail


def test_non_ngo_cannot_pass_verified_ngo_check():
    user = create_user("donor")
    ngo_role_checker = require_roles("ngo")

    with pytest.raises(HTTPException) as error:
        ngo_role_checker(current_user=user)

    assert error.value.status_code == 403
