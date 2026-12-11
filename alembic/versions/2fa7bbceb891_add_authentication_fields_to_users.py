
"""add authentication fields to users

Revision ID: 2fa7bbceb891
Revises: 21d22189e13a
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "2fa7bbceb891"
down_revision: Union[str, Sequence[str], None] = "21d22189e13a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "users",
        "password",
        new_column_name="hashed_password",
        existing_type=sa.String(length=255),
        existing_nullable=False
    )

    op.add_column(
        "users",
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true()
        )
    )

    op.add_column(
        "users",
        sa.Column(
            "is_verified",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true()
        )
    )


def downgrade() -> None:
    op.drop_column("users", "is_verified")
    op.drop_column("users", "is_active")

    op.alter_column(
        "users",
        "hashed_password",
        new_column_name="password",
        existing_type=sa.String(length=255),
        existing_nullable=False
    )
