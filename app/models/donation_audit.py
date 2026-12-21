
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text
)

from app.database.base import Base


class DonationAudit(Base):
    __tablename__ = "donation_audits"

    id = Column(Integer, primary_key=True, index=True)

    donation_id = Column(
        Integer,
        ForeignKey("donations.id"),
        nullable=False,
        index=True
    )

    previous_status = Column(String(30), nullable=True)
    new_status = Column(String(30), nullable=False)

    actor_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False
    )

    reason = Column(Text, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )
