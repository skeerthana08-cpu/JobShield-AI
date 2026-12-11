from sqlalchemy import Column, Integer, String, DateTime, Enum
from sqlalchemy.sql import func
from app.database.connection import Base
import enum


class VerificationStatus(str, enum.Enum):
    VERIFIED = "verified"
    NOT_VERIFIED = "not_verified"
    UNABLE_TO_VERIFY = "unable_to_verify"


class Company(Base):
    __tablename__ = "companies"

    id = Column(Integer, primary_key=True, index=True)
    company_name = Column(String(200), nullable=False, index=True)
    website = Column(String(255), nullable=True)
    email_domain = Column(String(150), nullable=True)
    registration_number = Column(String(100), nullable=True)
    verification_status = Column(
        Enum(VerificationStatus),
        default=VerificationStatus.UNABLE_TO_VERIFY,
        nullable=False
    )
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )
