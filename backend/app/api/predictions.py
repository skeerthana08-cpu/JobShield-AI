
import json
import io
import logging
from typing import Optional

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    UploadFile,
    File
)
from PIL import Image
import pytesseract
import fitz

from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.database.connection import get_db
from app.models.job import Job
from app.models.company import Company, VerificationStatus
from app.models.company_verification import CompanyVerification
from app.models.prediction import Prediction, PredictionLabel, RiskLevel
from app.models.detection_history import DetectionHistory
from app.risk_engine.risk_assessor import assess_job_risk


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/predictions", tags=["Predictions"])


# --------------------------------------------------
# PREDICTION REQUEST SCHEMA
# --------------------------------------------------

class PredictionRequest(BaseModel):
    description: str = Field(min_length=20)
    job_title: str = Field(default="Job opportunity", max_length=200)
    company_name: Optional[str] = None
    website_url: Optional[HttpUrl] = None
    recruiter_email: Optional[str] = None
    careers_url: Optional[HttpUrl] = None


# --------------------------------------------------
# ANALYZE JOB
# --------------------------------------------------

@router.post("/analyze")
def analyze_job(
    request: PredictionRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    try:
        # PERFORM ML PREDICTION AND RISK ASSESSMENT
        result = assess_job_risk(
            description=request.description,
            website_url=(
                str(request.website_url)
                if request.website_url else None
            ),
            recruiter_email=request.recruiter_email,
            careers_url=(
                str(request.careers_url)
                if request.careers_url else None
            ),
            job_title=request.job_title,
            company_name=request.company_name
        )

        # CREATE OR FIND COMPANY
        company = None

        if request.company_name and request.company_name.strip():

            company_name = request.company_name.strip()

            company = db.query(Company).filter(
                Company.company_name.ilike(company_name)
            ).first()

            website = (
                str(request.website_url)
                if request.website_url else None
            )

            email_domain = (
                request.recruiter_email.split("@")[-1].lower()
                if request.recruiter_email
                and "@" in request.recruiter_email
                else None
            )

            if not company:
                company = Company(
                    company_name=company_name,
                    website=website,
                    email_domain=email_domain,
                    verification_status=(
                        VerificationStatus.UNABLE_TO_VERIFY
                    )
                )

                db.add(company)
                db.flush()

            else:
                if website and not company.website:
                    company.website = website

                if email_domain and not company.email_domain:
                    company.email_domain = email_domain

        # CREATE JOB AND LINK COMPANY
        new_job = Job(
            user_id=current_user.id,
            company_id=company.id if company else None,
            job_title=request.job_title,
            job_description=request.description,
            application_url=(
                str(request.website_url)
                if request.website_url else None
            )
        )

        db.add(new_job)
        db.flush()

        # CREATE PLACEHOLDER COMPANY IF NAME IS MISSING
        if company is None and result.get("company_verification"):

            website = (
                str(request.website_url)
                if request.website_url else None
            )

            email_domain = (
                request.recruiter_email.split("@")[-1].lower()
                if request.recruiter_email
                and "@" in request.recruiter_email
                else None
            )

            company = Company(
                company_name=f"Unspecified company (Job #{new_job.id})",
                website=website,
                email_domain=email_domain,
                verification_status=(
                    VerificationStatus.UNABLE_TO_VERIFY
                )
            )

            db.add(company)
            db.flush()

            new_job.company_id = company.id

        # SAVE COMPANY VERIFICATION EVIDENCE
        if company and result.get("company_verification"):

            evidence = result["company_verification"]

            website = evidence.get("website_verification") or {}
            domain = evidence.get("domain_verification") or {}
            email = evidence.get("email_verification")
            careers = evidence.get("careers_verification")

            # COMPANY WEBSITE IDENTITY CHECK
            identity = (
                website.get("identity_verification") or {}
            )

            identity_status = identity.get(
                "status",
                "not_checked"
            )

            # CHECK FOR CLEAR NEGATIVE EVIDENCE
            has_clear_negative = (
                domain.get("status") == "inactive"
                or (
                    email is not None
                    and email.get("status") == "mismatch"
                )
                or identity_status == "mismatch"
            )

            # ALL REQUIRED CHECKS MUST PASS
            all_checks_passed = (
                website.get("status") in (
                    "accessible",
                    "job_title_found"
                )
                and domain.get("status") == "active"
                and identity_status == "match"
                and (
                    email is None
                    or email.get("status") == "match"
                )
                and (
                    careers is None
                    or careers.get("status") == "job_title_found"
                )
            )

            # DETERMINE OVERALL VERIFICATION STATUS
            if has_clear_negative:
                overall_status = VerificationStatus.NOT_VERIFIED

            elif all_checks_passed:
                overall_status = VerificationStatus.VERIFIED

            else:
                overall_status = (
                    VerificationStatus.UNABLE_TO_VERIFY
                )

            company.verification_status = overall_status

            verification_record = CompanyVerification(
                company_id=company.id,
                job_id=new_job.id,
                verification_source=(
                    "Automated Website, DNS, Email, "
                    "Company Identity and Careers Checks"
                ),
                evidence=json.dumps(evidence),
                verification_status=overall_status.value,
                verified_by=None
            )

            db.add(verification_record)

        # SAVE PREDICTION
        prediction_label = (
            PredictionLabel.GENUINE
            if result["ml_prediction"]["prediction"] == "0"
            else PredictionLabel.FAKE
        )

        risk_level = RiskLevel[result["risk_level"].upper()]

        new_prediction = Prediction(
            job_id=new_job.id,
            user_id=current_user.id,
            prediction_label=prediction_label,
            confidence_score=result["ml_prediction"]["confidence_score"],
            risk_score=result["risk_score"],
            suspicious_patterns=json.dumps(
                result["pattern_analysis"]["suspicious_patterns"]
            ),
            risk_level=risk_level,
            explanation=json.dumps(result["warnings"]),
            model_version="logistic_regression_tfidf_v1"
        )

        db.add(new_prediction)
        db.flush()

        # SAVE DETECTION HISTORY
        new_history = DetectionHistory(
            user_id=current_user.id,
            job_id=new_job.id,
            prediction_id=new_prediction.id
        )

        db.add(new_history)

        # COMMIT DATABASE CHANGES
        db.commit()

        result["ml_prediction"]["prediction"] = prediction_label.value

        return {
            **result,
            "job_id": new_job.id,
            "prediction_id": new_prediction.id,
            "history_id": new_history.id,
            "message": "Job analyzed and saved successfully"
        }

    except Exception as error:
        db.rollback()

        logger.exception("Job analysis failed: %s", error)

        raise HTTPException(
            status_code=500,
            detail=(
                "Could not analyze and save the job. "
                "Check backend logs."
            )
        ) from error


# --------------------------------------------------
# EXTRACT TEXT FROM IMAGE OR PDF
# --------------------------------------------------

@router.post("/extract-text")
async def extract_text_from_file(
    file: UploadFile = File(...),
    current_user=Depends(get_current_user)
):

    allowed_extensions = (".jpg", ".jpeg", ".png", ".pdf")
    filename = (file.filename or "").lower()

    if not filename.endswith(allowed_extensions):
        raise HTTPException(
            status_code=400,
            detail="Only JPG, JPEG, PNG and PDF files are supported."
        )

    content = await file.read()

    if not content:
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is empty."
        )

    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(
            status_code=400,
            detail="File size must be less than 10 MB."
        )

    try:
        if filename.endswith(".pdf"):

            document = fitz.open(
                stream=content,
                filetype="pdf"
            )

            try:
                extracted_pages = []

                for page in document:

                    page_text = page.get_text()

                    if len(page_text.strip()) < 20:

                        pixmap = page.get_pixmap(dpi=200)

                        image = Image.open(
                            io.BytesIO(pixmap.tobytes("png"))
                        )

                        page_text = pytesseract.image_to_string(image)

                    extracted_pages.append(page_text)

                extracted_text = "\n".join(extracted_pages)

            finally:
                document.close()

        else:
            image = Image.open(io.BytesIO(content))
            image.verify()

            image = Image.open(io.BytesIO(content))
            extracted_text = pytesseract.image_to_string(image)

        if len(extracted_text.strip()) < 20:
            raise HTTPException(
                status_code=422,
                detail=(
                    "Could not extract enough text. "
                    "Please upload a clearer image or PDF."
                )
            )

        return {
            "filename": file.filename,
            "extracted_text": extracted_text.strip(),
            "message": (
                "Text extracted successfully. "
                "Please review it before analysis."
            )
        }

    except HTTPException:
        raise

    except Exception as error:
        logger.exception(
            "File text extraction failed: %s",
            error
        )

        raise HTTPException(
            status_code=400,
            detail=(
                "Could not read this file. "
                "Please try another image or PDF."
            )
        ) from error

    finally:
        await file.close()


# --------------------------------------------------
# ANALYSIS HISTORY
# --------------------------------------------------

@router.get("/history")
def get_analysis_history(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):

    records = (
        db.query(DetectionHistory, Job, Prediction)
        .join(Job, DetectionHistory.job_id == Job.id)
        .join(Prediction, DetectionHistory.prediction_id == Prediction.id)
        .filter(DetectionHistory.user_id == current_user.id)
        .order_by(DetectionHistory.checked_at.desc())
        .all()
    )

    return [
        {
            "history_id": history.id,
            "job_id": job.id,
            "job_title": job.job_title,
            "prediction": prediction.prediction_label.value,
            "confidence_score": prediction.confidence_score,
            "risk_level": prediction.risk_level.value,
            "checked_at": (
                history.checked_at.isoformat()
                if history.checked_at else None
            )
        }
        for history, job, prediction in records
    ]


# --------------------------------------------------
# HISTORY DETAILS
# --------------------------------------------------

@router.get("/history/{history_id}")
def get_history_details(
    history_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):

    record = (
        db.query(DetectionHistory, Job, Prediction)
        .join(Job, DetectionHistory.job_id == Job.id)
        .join(Prediction, DetectionHistory.prediction_id == Prediction.id)
        .filter(
            DetectionHistory.id == history_id,
            DetectionHistory.user_id == current_user.id
        )
        .first()
    )

    if not record:
        raise HTTPException(
            status_code=404,
            detail="Analysis history not found"
        )

    history, job, prediction = record

    company_name = None
    company_verification = []

    if job.company_id:

        company = (
            db.query(Company)
            .filter(Company.id == job.company_id)
            .first()
        )

        if company:
            company_name = company.company_name

        # GET VERIFICATION EVIDENCE
        verification = (
            db.query(CompanyVerification)
            .filter(CompanyVerification.job_id == job.id)
            .order_by(CompanyVerification.created_at.desc())
            .first()
        )

        if verification:
            try:
                evidence = json.loads(
                    verification.evidence or "{}"
                )
            except (json.JSONDecodeError, TypeError):
                evidence = verification.evidence

            company_verification.append({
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

    return {
        "history_id": history.id,
        "job_id": job.id,
        "job_title": job.job_title,
        "job_description": job.job_description,
        "application_url": job.application_url,
        "company_name": company_name,
        "company_verification": company_verification,
        "prediction": prediction.prediction_label.value,
        "confidence_score": prediction.confidence_score,
        "risk_score": prediction.risk_score,
        "suspicious_patterns": json.loads(
            prediction.suspicious_patterns or "[]"
        ),
        "risk_level": prediction.risk_level.value,
        "warnings": json.loads(
            prediction.explanation or "[]"
        ),
        "checked_at": (
            history.checked_at.isoformat()
            if history.checked_at else None
        )
    }
