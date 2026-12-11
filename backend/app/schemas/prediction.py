from pydantic import BaseModel
from typing import Optional


class PredictionResponse(BaseModel):
    id: int
    job_id: int
    user_id: int
    prediction_label: str
    confidence_score: Optional[float] = None
    risk_level: str
    explanation: Optional[str] = None
    model_version: Optional[str] = None

    class Config:
        from_attributes = True