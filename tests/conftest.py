
import pytest

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from starlette.testclient import TestClient

from app.database.base import Base
from app.core.security import create_access_token
from app.database.connection import enable_foreign_keys, get_db
from app.main import app
from app.models.user import User
from app.models.donation import Donation
from app.models.donation_audit import DonationAudit

@pytest.fixture
def test_engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )

    event.listen(engine, "connect", enable_foreign_keys)
    Base.metadata.create_all(bind=engine)

    yield engine

    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def db_session(test_engine):
    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autocommit=False,
        autoflush=False
    )

    db = TestingSessionLocal()

    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def user_headers(db_session):
    def make_headers(role="ngo", verified=True, active=True):
        from uuid import uuid4

        user = User(name="Test", email=f"{uuid4()}@example.org", hashed_password="unused",
                    role=role, is_verified=verified, is_active=active)
        db_session.add(user)
        db_session.commit()
        return {"Authorization": f"Bearer {create_access_token(user.id)}"}

    return make_headers


@pytest.fixture
def volunteer_profile(client, user_headers):
    headers = user_headers("volunteer")
    response = client.put("/volunteer/profile", headers=headers,
                          json={"transport": "bike", "available": True})
    assert response.status_code == 200, response.text
    return headers, {"volunteer_id": response.json()["id"]}
