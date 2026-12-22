"""Volunteer availability and delivery assignments."""

import sqlalchemy as sa
from alembic import op

revision = "d813a4a619b2"
down_revision = "c497f6ab02de"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "volunteer_profiles",
        sa.Column("id", sa.Integer, sa.ForeignKey("users.id"), primary_key=True, autoincrement=False),
        sa.Column("transport", sa.String(30), nullable=False),
        sa.Column("available", sa.Boolean, nullable=False),
    )
    op.create_table(
        "volunteer_assignments",
        sa.Column("donation_id", sa.Integer, sa.ForeignKey("donations.id"), primary_key=True,
                  autoincrement=False),
        sa.Column("volunteer_id", sa.Integer, sa.ForeignKey("volunteer_profiles.id"), nullable=False),
        sa.Column("active_volunteer_id", sa.Integer, unique=True),
        sa.Column("assigned_by", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("active_volunteer_id IS NULL OR active_volunteer_id = volunteer_id",
                           name="ck_active_volunteer"),
    )


def downgrade():
    op.drop_table("volunteer_assignments")
    op.drop_table("volunteer_profiles")
