"""Persist matching decisions and active reservations."""

from alembic import op
import sqlalchemy as sa


revision = "c497f6ab02de"
down_revision = "ab357fa061cc"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "donation_matches",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("donation_id", sa.Integer, sa.ForeignKey("donations.id"), nullable=False),
        sa.Column("active_donation_id", sa.Integer, unique=True, nullable=True),
        sa.Column("requirement_id", sa.Integer, sa.ForeignKey("ngo_requirements.id"), nullable=False),
        sa.Column("matched_by_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("quantity", sa.Float, nullable=False),
        sa.Column("score", sa.Float, nullable=False),
        sa.Column("distance_km", sa.Float, nullable=False),
        sa.Column("score_breakdown", sa.JSON, nullable=False),
        sa.Column("explanation", sa.JSON, nullable=False),
        sa.Column("algorithm_version", sa.String(40), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "(status IN ('pending','accepted') AND active_donation_id IS NOT NULL "
            "AND active_donation_id = donation_id AND closed_at IS NULL) OR "
            "(status IN ('released','declined','cancelled','expired','completed') "
            "AND active_donation_id IS NULL AND closed_at IS NOT NULL)",
            name="ck_match_active",
        ),
        sa.CheckConstraint("score BETWEEN 0 AND 100 AND quantity > 0", name="ck_match_values"),
    )
    op.create_index("ix_match_donation", "donation_matches", ["donation_id"])
    op.create_index("ix_match_requirement", "donation_matches", ["requirement_id"])


def downgrade() -> None:
    op.drop_table("donation_matches")
