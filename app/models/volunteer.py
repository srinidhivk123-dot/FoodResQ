import sqlalchemy as sa

from app.database.base import Base


class VolunteerProfile(Base):
    __tablename__ = "volunteer_profiles"

    id = sa.Column(sa.Integer, sa.ForeignKey("users.id"), primary_key=True, autoincrement=False)
    transport = sa.Column(sa.String(30), nullable=False)
    available = sa.Column(sa.Boolean, nullable=False, default=False)


class Assignment(Base):
    __tablename__ = "volunteer_assignments"
    __table_args__ = (
        sa.CheckConstraint("active_volunteer_id IS NULL OR active_volunteer_id = volunteer_id",
                           name="ck_active_volunteer"),
    )

    donation_id = sa.Column(sa.Integer, sa.ForeignKey("donations.id"), primary_key=True,
                            autoincrement=False)
    volunteer_id = sa.Column(sa.Integer, sa.ForeignKey("volunteer_profiles.id"), nullable=False)
    active_volunteer_id = sa.Column(sa.Integer, unique=True)
    assigned_by = sa.Column(sa.Integer, sa.ForeignKey("users.id"), nullable=False)
    assigned_at = sa.Column(sa.DateTime(timezone=True), nullable=False)
