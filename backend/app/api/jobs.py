
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.job import Job
from app.models.user import UserRole
from app.schemas.job import JobCreate, JobResponse
from app.api.auth import get_current_user


router = APIRouter(prefix="/jobs", tags=["Jobs"])


# --------------------------------------------------
# CREATE JOB
# --------------------------------------------------

@router.post(
    "/",
    response_model=JobResponse,
    status_code=status.HTTP_201_CREATED
)
def create_job(
    job_data: JobCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    new_job = Job(
        user_id=current_user.id,
        job_title=job_data.job_title,
        job_description=job_data.job_description,
        location=job_data.location,
        job_type=job_data.job_type,
        salary=job_data.salary,
        application_url=(
            str(job_data.application_url)
            if job_data.application_url else None
        )
    )

    db.add(new_job)
    db.commit()
    db.refresh(new_job)

    return new_job


# --------------------------------------------------
# GET ALL JOBS FOR ADMIN / OWN JOBS FOR STUDENT
# --------------------------------------------------

@router.get("/", response_model=list[JobResponse])
def get_jobs(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    query = db.query(Job)

    if current_user.role != UserRole.ADMIN:
        query = query.filter(Job.user_id == current_user.id)

    return query.order_by(Job.created_at.desc()).all()


# --------------------------------------------------
# GET ONE JOB
# --------------------------------------------------

@router.get("/{job_id}", response_model=JobResponse)
def get_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    query = db.query(Job).filter(Job.id == job_id)

    if current_user.role != UserRole.ADMIN:
        query = query.filter(Job.user_id == current_user.id)

    job = query.first()

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found"
        )

    return job
