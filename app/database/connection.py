
from sqlalchemy import create_engine, event
from sqlite3 import Connection
from sqlalchemy.orm import sessionmaker, Session

from app.core.config import settings
from app.database.base import Base


DATABASE_URL = settings.database_url

connect_args = {}

if DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}


engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args
)


def enable_foreign_keys(connection: Connection, record: object) -> None:
    previous = connection.autocommit
    connection.autocommit = True
    try:
        connection.execute("PRAGMA foreign_keys=ON").close()
    finally:
        connection.autocommit = previous


if engine.dialect.name == "sqlite":
    event.listen(engine, "connect", enable_foreign_keys)


SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False
)


def get_db():
    db: Session = SessionLocal()

    try:
        yield db
    finally:
        db.close()
