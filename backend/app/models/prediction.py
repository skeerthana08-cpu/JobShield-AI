
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Enum, Text
from sqlalchemy.sql import func
from app.database.connection import Base
import enum


class PredictionLabel(str, enum.Enum):
    GENUINE = "genuine"
    FAKE = "fake"


class RiskLevel(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Prediction(Base):
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, index=True)

    job_id = Column(Integer, ForeignKey("jobs.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    prediction_label = Column(
        Enum(PredictionLabel),
        nullable=False
    )

    confidence_score = Column(Float, nullable=True)

    # Newly added fields
    risk_score = Column(Integer, nullable=True)
    suspicious_patterns = Column(Text, nullable=True)

    risk_level = Column(
        Enum(RiskLevel),
        nullable=False
    )

    explanation = Column(Text, nullable=True)

    model_version = Column(String(50), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )
