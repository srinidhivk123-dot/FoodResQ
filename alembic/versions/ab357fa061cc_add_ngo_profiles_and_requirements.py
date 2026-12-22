"""Add NGO profiles and requirements."""

from alembic import op
import sqlalchemy as sa

revision = "ab357fa061cc"
down_revision = "8f12e0bc385b"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ngo_profiles",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("ngo_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False, unique=True),
        sa.Column("latitude", sa.Float, nullable=False),
        sa.Column("longitude", sa.Float, nullable=False),
        sa.Column("max_pickup_distance_km", sa.Float, nullable=False),
        sa.Column("pickup_preparation_minutes", sa.Integer, nullable=False),
        sa.Column("is_accepting_donations", sa.Boolean, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("latitude BETWEEN -90 AND 90", name="ck_profile_latitude"),
        sa.CheckConstraint("longitude BETWEEN -180 AND 180", name="ck_profile_longitude"),
        sa.CheckConstraint("max_pickup_distance_km > 0", name="ck_profile_radius"),
        sa.CheckConstraint("pickup_preparation_minutes >= 0", name="ck_profile_minutes"),
    )
    op.create_table(
        "ngo_requirements",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("ngo_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("food_type", sa.String(30), nullable=False),
        sa.Column("required_quantity", sa.Float, nullable=False),
        sa.Column("max_capacity", sa.Float, nullable=False),
        sa.Column("unit", sa.String(30), nullable=False),
        sa.Column("is_active", sa.Boolean, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("food_type IN ('vegetarian', 'non_vegetarian')", name="ck_requirement_food"),
        sa.CheckConstraint("required_quantity > 0", name="ck_requirement_quantity"),
        sa.CheckConstraint("max_capacity > 0", name="ck_requirement_capacity"),
        sa.CheckConstraint("length(trim(unit)) > 0 AND unit = lower(trim(unit))", name="ck_requirement_unit"),
        sa.UniqueConstraint("ngo_id", "food_type", "unit", name="uq_ngo_requirement"),
    )


def downgrade() -> None:
    op.drop_table("ngo_requirements")
    op.drop_table("ngo_profiles")
