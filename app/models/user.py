
from sqlalchemy import Boolean, Column, Integer, String
from sqlalchemy.orm import relationship
from app.database.base import Base


class User(Base):
    __tablename__ = "users"
    confirmed_matches = relationship("DonationMatch", back_populates="matched_by")

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(150), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    is_verified = Column(Boolean, nullable=False, default=True)

    ngo_profile = relationship("NgoProfile", back_populates="ngo", uselist=False)
    ngo_requirements = relationship("NgoRequirement", back_populates="ngo")
