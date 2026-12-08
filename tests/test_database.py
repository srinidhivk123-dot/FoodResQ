
from sqlalchemy import text

from app.database.base import Base
from app.models.user import User


def test_database_connection(db_session):
    result = db_session.execute(text("SELECT 1"))

    assert result.scalar_one() == 1


def test_user_model_metadata():
    assert User.__tablename__ == "users"
    assert "users" in Base.metadata.tables
