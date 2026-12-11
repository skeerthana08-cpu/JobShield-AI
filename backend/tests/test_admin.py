import json

import pytest

from app.models.company import Company, VerificationStatus
from app.models.company_verification import CompanyVerification
from app.models.job import Job
from app.models.prediction import Prediction, PredictionLabel, RiskLevel


pytestmark = pytest.mark.baseline


# ---------------------------------------------------------------------------
# 13. Admin Dashboard APIs & Role Enforcement
# ---------------------------------------------------------------------------

def test_admin_endpoints_reject_student_with_403(client, student_headers):
    for path in ["/admin/dashboard", "/admin/users", "/admin/jobs", "/admin/companies"]:
        response = client.get(path, headers=student_headers)
        assert response.status_code == 403
        assert response.json()["detail"] == "Admin access required"


def test_admin_endpoints_reject_unauthenticated_with_403(client):
    for path in ["/admin/dashboard", "/admin/users", "/admin/jobs", "/admin/companies"]:
        response = client.get(path)
        assert response.status_code == 403


def test_admin_dashboard_users_jobs_and_companies(
    client,
    student_user,
    admin_user,
    student_headers,
    admin_headers,
    mock_ml_predictor,
    mock_company_verification_pass,
):
    analyze = client.post(
        "/predictions/analyze",
        headers=student_headers,
        json={
            "job_title": "DevOps Intern",
            "company_name": "CloudWorks",
            "description": (
                "Assist with Linux server monitoring, CI workflows, and Docker "
                "containers alongside senior engineers."
            ),
            "website_url": "https://cloudworks.example",
            "recruiter_email": "hr@cloudworks.example",
        },
    )
    assert analyze.status_code == 200

    dash = client.get("/admin/dashboard", headers=admin_headers)
    assert dash.status_code == 200
    stats = dash.json()["statistics"]
    assert stats["total_users"] == 2
    assert stats["total_jobs"] == 1
    assert stats["total_predictions"] == 1
    assert stats["total_companies"] == 1
    assert stats["total_verifications"] == 1
    assert stats["total_reports"] == 0

    users_resp = client.get("/admin/users", headers=admin_headers)
    assert users_resp.status_code == 200
    assert users_resp.json()["total_users"] == 2
    emails = {u["email"] for u in users_resp.json()["users"]}
    assert emails == {student_user.email, admin_user.email}

    jobs_resp = client.get("/admin/jobs", headers=admin_headers)
    assert jobs_resp.status_code == 200
    assert jobs_resp.json()["total_jobs"] == 1
    job_item = jobs_resp.json()["jobs"][0]
    assert job_item["job_title"] == "DevOps Intern"
    assert job_item["company"]["company_name"] == "CloudWorks"
    assert job_item["prediction"]["label"] == "genuine"

    companies_resp = client.get("/admin/companies", headers=admin_headers)
    assert companies_resp.status_code == 200
    assert companies_resp.json()["total_companies"] == 1
    company_item = companies_resp.json()["companies"][0]
    assert company_item["company_name"] == "CloudWorks"
    assert len(company_item["verification_history"]) == 1


@pytest.mark.known_bug
@pytest.mark.xfail(
    strict=True,
    reason="admin.py keys verification_map by company_id instead of job_id, mixing per-job verification evidence",
)
def test_admin_jobs_maps_verification_by_job_id_not_company_id(
    client, db_session, student_user, admin_headers
):
    company = Company(
        company_name="Shared Corp",
        website="https://shared.example",
        verification_status=VerificationStatus.VERIFIED,
    )
    db_session.add(company)
    db_session.flush()

    job_one = Job(
        user_id=student_user.id,
        company_id=company.id,
        job_title="Verified Role",
        job_description="Legitimate role posted by verified recruiter.",
    )
    job_two = Job(
        user_id=student_user.id,
        company_id=company.id,
        job_title="Spoofed Role",
        job_description="Suspicious role posted using the same company name.",
    )
    db_session.add_all([job_one, job_two])
    db_session.flush()

    db_session.add_all(
        [
            Prediction(
                job_id=job_one.id,
                user_id=student_user.id,
                prediction_label=PredictionLabel.GENUINE,
                confidence_score=90.0,
                risk_score=0,
                risk_level=RiskLevel.LOW,
            ),
            Prediction(
                job_id=job_two.id,
                user_id=student_user.id,
                prediction_label=PredictionLabel.FAKE,
                confidence_score=85.0,
                risk_score=65,
                risk_level=RiskLevel.HIGH,
            ),
            CompanyVerification(
                company_id=company.id,
                job_id=job_one.id,
                verification_source="Automated Checks",
                evidence=json.dumps({"tag": "job_one_verified"}),
                verification_status="verified",
            ),
            CompanyVerification(
                company_id=company.id,
                job_id=job_two.id,
                verification_source="Automated Checks",
                evidence=json.dumps({"tag": "job_two_not_verified"}),
                verification_status="not_verified",
            ),
        ]
    )
    db_session.commit()

    response = client.get("/admin/jobs", headers=admin_headers)
    assert response.status_code == 200
    jobs_by_id = {item["job_id"]: item for item in response.json()["jobs"]}

    assert (
        jobs_by_id[job_one.id]["company"]["verification_details"]["verification_status"]
        == "verified"
    )
    assert (
        jobs_by_id[job_two.id]["company"]["verification_details"]["verification_status"]
        == "not_verified"
    )
