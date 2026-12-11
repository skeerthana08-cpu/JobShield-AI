
from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey,
    Enum
)
from sqlalchemy.sql import func
from app.database.connection import Base
import enum


class JobType(str, enum.Enum):
    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    INTERNSHIP = "internship"
    CONTRACT = "contract"


class Job(Base):
    __tablename__ = "jobs"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    company_id = Column(
        Integer,
        ForeignKey("companies.id"),
        nullable=True
    )

    # Student who submitted the job
    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=True,
        index=True
    )

    job_title = Column(
        String(200),
        nullable=False
    )

    job_description = Column(
        Text,
        nullable=False
    )

    location = Column(
        String(200),
        nullable=True
    )

    job_type = Column(
        Enum(JobType),
        nullable=True
    )

    salary = Column(
        String(100),
        nullable=True
    )

    application_url = Column(
        String(500),
        nullable=True
    )

    source = Column(
        String(50),
        default="manual"
    )

    content_fingerprint = Column(
        String(64),
        unique=True,
        nullable=True
    )

    posted_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )
