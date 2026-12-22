import sqlalchemy as sa
from sqlalchemy.orm import relationship

from app.database.base import Base


class DonationMatch(Base):
    __tablename__ = "donation_matches"
    __table_args__ = (
        sa.CheckConstraint(
            "(status IN ('pending','accepted') AND active_donation_id IS NOT NULL "
            "AND active_donation_id = donation_id AND closed_at IS NULL) OR "
            "(status IN ('released','declined','cancelled','expired','completed') "
            "AND active_donation_id IS NULL AND closed_at IS NOT NULL)",
            name="ck_match_active",
        ),
        sa.CheckConstraint("score BETWEEN 0 AND 100 AND quantity > 0", name="ck_match_values"),
        sa.Index("ix_match_donation", "donation_id"),
        sa.Index("ix_match_requirement", "requirement_id"),
    )

    id = sa.Column(sa.Integer, primary_key=True)
    donation_id = sa.Column(sa.Integer, sa.ForeignKey("donations.id"), nullable=False)
    active_donation_id = sa.Column(sa.Integer, unique=True, nullable=True)
    requirement_id = sa.Column(sa.Integer, sa.ForeignKey("ngo_requirements.id"), nullable=False)
    matched_by_id = sa.Column(sa.Integer, sa.ForeignKey("users.id"), nullable=False)
    quantity = sa.Column(sa.Float, nullable=False)
    score = sa.Column(sa.Float, nullable=False)
    distance_km = sa.Column(sa.Float, nullable=False)
    score_breakdown = sa.Column(sa.JSON, nullable=False)
    explanation = sa.Column(sa.JSON, nullable=False)
    algorithm_version = sa.Column(sa.String(40), nullable=False)
    status = sa.Column(sa.String(20), nullable=False)
    created_at = sa.Column(sa.DateTime(timezone=True), nullable=False)
    responded_at = sa.Column(sa.DateTime(timezone=True), nullable=True)
    closed_at = sa.Column(sa.DateTime(timezone=True), nullable=True)

    donation = relationship("Donation", back_populates="matches")
    requirement = relationship("NgoRequirement", back_populates="matches")
    matched_by = relationship("User", back_populates="confirmed_matches")

    @property
    def ngo_id(self) -> int:
        return self.requirement.ngo_id
