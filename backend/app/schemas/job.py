from pydantic import BaseModel, Field
from typing import Optional


class JobCreate(BaseModel):
    job_title: str = Field(min_length=2, max_length=200)
    job_description: str = Field(min_length=20)
    location: Optional[str] = None
    job_type: Optional[str] = None
    salary: Optional[str] = None
    application_url: Optional[str] = None


class JobResponse(BaseModel):
    id: int
    company_id: Optional[int] = None
    job_title: str
    job_description: str
    location: Optional[str] = None
    job_type: Optional[str] = None
    salary: Optional[str] = None
    application_url: Optional[str] = None

    class Config:
        from_attributes = True