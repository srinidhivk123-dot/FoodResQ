from datetime import datetime, timezone

import sqlalchemy as sa
from sqlalchemy.orm import relationship, validates

from app.database.base import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class NgoRequirement(Base):
    __tablename__ = "ngo_requirements"
    matches = relationship("DonationMatch", back_populates="requirement")
    __table_args__ = (
        sa.CheckConstraint("food_type IN ('vegetarian', 'non_vegetarian')", name="ck_requirement_food"),
        sa.CheckConstraint("required_quantity > 0", name="ck_requirement_quantity"),
        sa.CheckConstraint("max_capacity > 0", name="ck_requirement_capacity"),
        sa.CheckConstraint("length(trim(unit)) > 0 AND unit = lower(trim(unit))", name="ck_requirement_unit"),
        sa.UniqueConstraint("ngo_id", "food_type", "unit", name="uq_ngo_requirement"),
    )

    id = sa.Column(sa.Integer, primary_key=True)
    ngo_id = sa.Column(sa.Integer, sa.ForeignKey("users.id"), nullable=False)
    food_type = sa.Column(sa.String(30), nullable=False)
    required_quantity = sa.Column(sa.Float, nullable=False)
    max_capacity = sa.Column(sa.Float, nullable=False)
    unit = sa.Column(sa.String(30), nullable=False)
    is_active = sa.Column(sa.Boolean, nullable=False, default=True)
    created_at = sa.Column(sa.DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = sa.Column(sa.DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    ngo = relationship("User", back_populates="ngo_requirements")

    @validates("unit")
    def normalize_unit(self, key: str, value: str) -> str:
        return value.strip().lower()
