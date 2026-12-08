
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session


def check_database_connection(db: Session) -> bool:
    try:
        result = db.execute(text("SELECT 1"))
        return result.scalar_one() == 1
    except SQLAlchemyError:
        return False
