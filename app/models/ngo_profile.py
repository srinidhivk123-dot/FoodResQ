from datetime import datetime, timezone

import sqlalchemy as sa
from sqlalchemy.orm import relationship

from app.database.base import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class NgoProfile(Base):
    __tablename__ = "ngo_profiles"
    __table_args__ = (
        sa.CheckConstraint("latitude BETWEEN -90 AND 90", name="ck_profile_latitude"),
        sa.CheckConstraint("longitude BETWEEN -180 AND 180", name="ck_profile_longitude"),
        sa.CheckConstraint("max_pickup_distance_km > 0", name="ck_profile_radius"),
        sa.CheckConstraint("pickup_preparation_minutes >= 0", name="ck_profile_minutes"),
    )

    id = sa.Column(sa.Integer, primary_key=True)
    ngo_id = sa.Column(sa.Integer, sa.ForeignKey("users.id"), nullable=False, unique=True)
    latitude = sa.Column(sa.Float, nullable=False)
    longitude = sa.Column(sa.Float, nullable=False)
    max_pickup_distance_km = sa.Column(sa.Float, nullable=False)
    pickup_preparation_minutes = sa.Column(sa.Integer, nullable=False)
    is_accepting_donations = sa.Column(sa.Boolean, nullable=False, default=False)
    created_at = sa.Column(sa.DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = sa.Column(sa.DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    ngo = relationship("User", back_populates="ngo_profile")
