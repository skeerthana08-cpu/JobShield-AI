
import json

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.api.auth import get_admin_user

from app.models.user import User
from app.models.job import Job
from app.models.prediction import Prediction
from app.models.report import Report
from app.models.company import Company
from app.models.company_verification import CompanyVerification


router = APIRouter(
    prefix="/admin",
    tags=["Admin Dashboard"]
)


# --------------------------------------------------
# ADMIN DASHBOARD STATISTICS
# --------------------------------------------------

@router.get("/dashboard")
def get_admin_dashboard(
    db: Session = Depends(get_db),
    admin=Depends(get_admin_user)
):
    total_users = db.query(User).count()
    total_jobs = db.query(Job).count()
    total_predictions = db.query(Prediction).count()
    total_reports = db.query(Report).count()
    total_companies = db.query(Company).count()
    total_verifications = db.query(CompanyVerification).count()

    return {
        "message": "Admin dashboard statistics",
        "statistics": {
            "total_users": total_users,
            "total_jobs": total_jobs,
            "total_predictions": total_predictions,
            "total_reports": total_reports,
            "total_companies": total_companies,
            "total_verifications": total_verifications
        }
    }


# --------------------------------------------------
# ADMIN-ONLY USER MANAGEMENT
# --------------------------------------------------

@router.get("/users")
def get_all_users(
    db: Session = Depends(get_db),
    admin=Depends(get_admin_user)
):
    users = (
        db.query(User)
        .order_by(User.id.desc())
        .all()
    )

    return {
        "message": "User list retrieved successfully",
        "total_users": len(users),
        "users": [
            {
                "id": user.id,
                "full_name": user.full_name,
                "email": user.email,
                "role": (
                    user.role.value
                    if user.role else None
                ),
                "is_active": user.is_active,
                "created_at": (
                    user.created_at.isoformat()
                    if user.created_at else None
                )
            }
            for user in users
        ]
    }


# --------------------------------------------------
# ADMIN JOB MANAGEMENT
# --------------------------------------------------

@router.get("/jobs")
def get_all_jobs(
    db: Session = Depends(get_db),
    admin=Depends(get_admin_user)
):

    # Fetch all jobs
    all_jobs = (
        db.query(Job)
        .order_by(Job.created_at.desc())
        .all()
    )

    # Fetch all companies
    all_companies = db.query(Company).all()

    company_map = {
        company.id: company
        for company in all_companies
    }

    # Fetch predictions, newest first
    all_predictions = (
        db.query(Prediction)
        .order_by(
            Prediction.created_at.desc(),
            Prediction.id.desc()
        )
        .all()
    )

    # Keep latest prediction for each job
    prediction_map = {}

    for prediction in all_predictions:
        if prediction.job_id not in prediction_map:
            prediction_map[prediction.job_id] = prediction

    # Fetch company verification records, newest first
    all_verifications = (
        db.query(CompanyVerification)
        .order_by(
            CompanyVerification.created_at.desc(),
            CompanyVerification.id.desc()
        )
        .all()
    )

    # Keep latest verification for each company
    verification_map = {}

    for verification in all_verifications:
        if verification.company_id not in verification_map:
            verification_map[verification.company_id] = verification

    jobs = []

    for job in all_jobs:

        company = company_map.get(job.company_id)
        prediction = prediction_map.get(job.id)

        verification = (
            verification_map.get(company.id)
            if company else None
        )

        # Decode stored verification evidence
        verification_evidence = None

        if verification and verification.evidence:
            try:
                verification_evidence = json.loads(
                    verification.evidence
                )
            except (json.JSONDecodeError, TypeError):
                verification_evidence = {
                    "message": "Stored verification evidence could not be decoded"
                }

        # Company information
        company_data = None

        if company:
            company_data = {
                "company_id": company.id,
                "company_name": company.company_name,
                "website": company.website,
                "email_domain": company.email_domain,
                "verification_status": (
                    company.verification_status.value
                    if company.verification_status else None
                ),

                "verification_details": {
                    "verification_id": verification.id,
                    "verification_source": verification.verification_source,
                    "verification_status": verification.verification_status,
                    "evidence": verification_evidence,
                    "verified_at": (
                        verification.verified_at.isoformat()
                        if verification.verified_at else None
                    ),
                    "created_at": (
                        verification.created_at.isoformat()
                        if verification.created_at else None
                    )
                } if verification else None
            }

        # Prediction information
        prediction_data = None

        if prediction:
            prediction_data = {
                "label": (
                    prediction.prediction_label.value
                    if prediction.prediction_label else None
                ),
                "confidence_score": prediction.confidence_score,
                "risk_score": prediction.risk_score,
                "risk_level": (
                    prediction.risk_level.value
                    if prediction.risk_level else None
                ),
                "suspicious_patterns": prediction.suspicious_patterns,
                "explanation": prediction.explanation,
                "model_version": prediction.model_version
            }

        jobs.append({
            "job_id": job.id,
            "job_title": job.job_title,
            "job_description": job.job_description,
            "location": job.location,

            "job_type": (
                job.job_type.value
                if job.job_type else None
            ),

            "salary": job.salary,
            "application_url": job.application_url,
            "submitted_by_user_id": job.user_id,

            "created_at": (
                job.created_at.isoformat()
                if job.created_at else None
            ),

            "company": company_data,
            "prediction": prediction_data
        })

    return {
        "message": "Jobs retrieved successfully",
        "total_jobs": len(jobs),
        "jobs": jobs
    }


# --------------------------------------------------
# ADMIN COMPANY VERIFICATION HISTORY
# --------------------------------------------------

@router.get("/companies")
def get_all_companies(
    db: Session = Depends(get_db),
    admin=Depends(get_admin_user)
):

    companies = (
        db.query(Company)
        .order_by(Company.id.desc())
        .all()
    )

    results = []

    for company in companies:

        verifications = (
            db.query(CompanyVerification)
            .filter(
                CompanyVerification.company_id == company.id
            )
            .order_by(
                CompanyVerification.created_at.desc(),
                CompanyVerification.id.desc()
            )
            .all()
        )

        verification_history = []

        for verification in verifications:

            try:
                evidence = (
                    json.loads(verification.evidence)
                    if verification.evidence else None
                )
            except (json.JSONDecodeError, TypeError):
                evidence = None

            verification_history.append({
                "verification_id": verification.id,
                "verification_source": verification.verification_source,
                "verification_status": verification.verification_status,
                "evidence": evidence,
                "verified_at": (
                    verification.verified_at.isoformat()
                    if verification.verified_at else None
                ),
                "created_at": (
                    verification.created_at.isoformat()
                    if verification.created_at else None
                )
            })

        results.append({
            "company_id": company.id,
            "company_name": company.company_name,
            "website": company.website,
            "email_domain": company.email_domain,
            "registration_number": company.registration_number,
            "verification_status": (
                company.verification_status.value
                if company.verification_status else None
            ),
            "verification_history": verification_history
        })

    return {
        "message": "Companies retrieved successfully",
        "total_companies": len(results),
        "companies": results
    }
