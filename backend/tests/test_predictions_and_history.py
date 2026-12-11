import pytest

from app.models.company import Company, VerificationStatus
from app.models.company_verification import CompanyVerification
from app.models.detection_history import DetectionHistory
from app.models.job import Job
from app.models.prediction import Prediction


pytestmark = pytest.mark.baseline


# ---------------------------------------------------------------------------
# 5 & 12. Job Analysis Persistence, Student History & Ownership Isolation
# ---------------------------------------------------------------------------

def test_analyze_job_persists_records_and_returns_result(
    client,
    db_session,
    student_headers,
    mock_ml_predictor,
    mock_company_verification_pass,
):
    payload = {
        "job_title": "Python Backend Intern",
        "company_name": "Example Corp",
        "description": (
            "Join our engineering team to build FastAPI services, write automated "
            "tests, and learn cloud deployment."
        ),
        "website_url": "https://example.com",
        "recruiter_email": "hr@example.com",
        "careers_url": "https://example.com/careers",
    }

    response = client.post("/predictions/analyze", json=payload, headers=student_headers)

    assert response.status_code == 200
    data = response.json()
    assert data["risk_score"] == 0
    assert data["risk_level"] == "Low"
    assert data["ml_prediction"]["prediction"] == "genuine"
    assert data["job_id"] >= 1
    assert data["prediction_id"] >= 1
    assert data["history_id"] >= 1

    assert db_session.query(Company).count() == 1
    assert db_session.query(Job).count() == 1
    assert db_session.query(Prediction).count() == 1
    assert db_session.query(DetectionHistory).count() == 1
    assert db_session.query(CompanyVerification).count() == 1

    company = db_session.query(Company).first()
    assert company.company_name == "Example Corp"
    assert company.verification_status == VerificationStatus.VERIFIED


def test_analyze_job_rejects_short_description_with_422(client, student_headers):
    response = client.post(
        "/predictions/analyze",
        json={"description": "Too short"},
        headers=student_headers,
    )
    assert response.status_code == 422


def test_analyze_job_rejects_invalid_url_with_422(client, student_headers):
    response = client.post(
        "/predictions/analyze",
        json={
            "description": "Legitimate job description with enough characters here.",
            "website_url": "not-a-valid-url",
        },
        headers=student_headers,
    )
    assert response.status_code == 422


def test_student_history_and_cross_student_ownership_isolation(
    client,
    student_headers,
    second_student_headers,
    mock_ml_predictor,
    mock_company_verification_pass,
):
    analyze_resp = client.post(
        "/predictions/analyze",
        headers=student_headers,
        json={
            "job_title": "Data Analyst Intern",
            "company_name": "Example Corp",
            "description": (
                "Analyze business metrics using SQL and Python dashboards with "
                "guidance from senior analysts."
            ),
            "website_url": "https://example.com",
            "recruiter_email": "hr@example.com",
        },
    )
    assert analyze_resp.status_code == 200
    history_id = analyze_resp.json()["history_id"]

    # Owner sees the record in list and details
    owner_list = client.get("/predictions/history", headers=student_headers)
    assert owner_list.status_code == 200
    assert len(owner_list.json()) == 1
    assert owner_list.json()[0]["history_id"] == history_id

    owner_detail = client.get(
        f"/predictions/history/{history_id}", headers=student_headers
    )
    assert owner_detail.status_code == 200
    detail = owner_detail.json()
    assert detail["job_title"] == "Data Analyst Intern"
    assert detail["company_name"] == "Example Corp"
    assert len(detail["company_verification"]) == 1

    # Another student cannot see it in list or access its detail endpoint
    other_list = client.get("/predictions/history", headers=second_student_headers)
    assert other_list.status_code == 200
    assert other_list.json() == []

    other_detail = client.get(
        f"/predictions/history/{history_id}", headers=second_student_headers
    )
    assert other_detail.status_code == 404
    assert other_detail.json()["detail"] == "Analysis history not found"


# ---------------------------------------------------------------------------
# Known Bugs in Company Creation / Status Updates
# ---------------------------------------------------------------------------

@pytest.mark.known_bug
@pytest.mark.xfail(
    strict=True,
    reason="predictions.py creates 'Unspecified company (Job #N)' placeholder rows when company_name is omitted",
)
def test_analyze_without_company_name_avoids_placeholder_company(
    client,
    db_session,
    student_headers,
    mock_ml_predictor,
    mock_company_verification_pass,
):
    response = client.post(
        "/predictions/analyze",
        headers=student_headers,
        json={
            "job_title": "QA Engineer",
            "company_name": None,
            "description": "Write end-to-end tests for web applications and APIs.",
            "website_url": "https://example.com",
        },
    )
    assert response.status_code == 200
    assert db_session.query(Company).count() == 0


@pytest.mark.known_bug
@pytest.mark.xfail(
    strict=True,
    reason="predictions.py overwrites shared Company.verification_status globally on later spoofed submissions",
)
def test_spoofed_submission_does_not_overwrite_verified_company_status(
    client,
    db_session,
    student_headers,
    mock_ml_predictor,
    monkeypatch,
):
    # First submission verifies Acme Corp
    monkeypatch.setattr(
        "app.risk_engine.risk_assessor.verify_company",
        lambda **_kw: {
            "website_verification": {"status": "accessible", "status_code": 200},
            "domain_verification": {"status": "active"},
            "email_verification": {"status": "match"},
            "careers_verification": None,
        },
    )
    first = client.post(
        "/predictions/analyze",
        headers=student_headers,
        json={
            "job_title": "Software Engineer",
            "company_name": "Acme Corp",
            "description": "Build distributed services with experienced teammates.",
            "website_url": "https://acme.example",
            "recruiter_email": "hr@acme.example",
        },
    )
    assert first.status_code == 200
    company = db_session.query(Company).filter(Company.company_name == "Acme Corp").first()
    assert company.verification_status == VerificationStatus.VERIFIED

    # Second submission spoofs Acme Corp with mismatched recruiter email
    monkeypatch.setattr(
        "app.risk_engine.risk_assessor.verify_company",
        lambda **_kw: {
            "website_verification": {"status": "accessible", "status_code": 200},
            "domain_verification": {"status": "active"},
            "email_verification": {"status": "mismatch"},
            "careers_verification": None,
        },
    )
    second = client.post(
        "/predictions/analyze",
        headers=student_headers,
        json={
            "job_title": "Data Entry",
            "company_name": "Acme Corp",
            "description": "Work from home data entry opportunity with flexible hours.",
            "website_url": "https://acme.example",
            "recruiter_email": "scammer@gmail.com",
        },
    )
    assert second.status_code == 200

    db_session.refresh(company)
    assert company.verification_status == VerificationStatus.VERIFIED
