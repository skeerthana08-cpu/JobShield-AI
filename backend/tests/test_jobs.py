import pytest
from fastapi.testclient import TestClient

from app.main import app


pytestmark = pytest.mark.baseline


# ---------------------------------------------------------------------------
# Jobs CRUD & Ownership
# ---------------------------------------------------------------------------

def test_create_and_list_own_jobs_student_vs_admin(
    client, student_headers, second_student_headers, admin_headers
):
    create_one = client.post(
        "/jobs/",
        headers=student_headers,
        json={
            "job_title": "Frontend Intern",
            "job_description": "Build accessible React components and write tests.",
            "location": "Remote",
            "job_type": "internship",
            "salary": "25000/month",
            "application_url": "https://example.com/apply",
        },
    )
    assert create_one.status_code == 201
    job_id = create_one.json()["id"]

    create_two = client.post(
        "/jobs/",
        headers=second_student_headers,
        json={
            "job_title": "Cloud Intern",
            "job_description": "Manage CI/CD pipelines and monitor cloud workloads.",
        },
    )
    assert create_two.status_code == 201

    # Student 1 only sees own job
    s1_jobs = client.get("/jobs/", headers=student_headers)
    assert s1_jobs.status_code == 200
    assert [j["id"] for j in s1_jobs.json()] == [job_id]

    # Student 2 cannot fetch Student 1's job by ID
    forbidden_get = client.get(f"/jobs/{job_id}", headers=second_student_headers)
    assert forbidden_get.status_code == 404

    # Admin sees all jobs and can fetch Student 1's job
    admin_jobs = client.get("/jobs/", headers=admin_headers)
    assert admin_jobs.status_code == 200
    assert len(admin_jobs.json()) == 2

    admin_get = client.get(f"/jobs/{job_id}", headers=admin_headers)
    assert admin_get.status_code == 200
    assert admin_get.json()["job_title"] == "Frontend Intern"


# ---------------------------------------------------------------------------
# Known Bugs & Security Gaps in JobCreate Schema
# ---------------------------------------------------------------------------

@pytest.mark.security_gap
@pytest.mark.xfail(
    strict=True,
    reason="JobCreate.application_url uses str instead of HttpUrl, allowing javascript: URLs",
)
def test_create_job_rejects_javascript_application_url(client, student_headers):
    response = client.post(
        "/jobs/",
        headers=student_headers,
        json={
            "job_title": "Unsafe URL Test",
            "job_description": "Job description long enough to satisfy min_length.",
            "application_url": "javascript:alert(1)",
        },
    )
    assert response.status_code == 422


@pytest.mark.known_bug
@pytest.mark.xfail(
    strict=True,
    reason="JobCreate.job_type accepts arbitrary str and raises SQLAlchemy LookupError (500) instead of 422",
)
def test_create_job_invalid_job_type_returns_422(client, student_headers):
    # Use client's active get_db override with raise_server_exceptions=False
    non_raising_client = TestClient(app, raise_server_exceptions=False)
    response = non_raising_client.post(
        "/jobs/",
        headers=student_headers,
        json={
            "job_title": "Invalid Type Test",
            "job_description": "Job description long enough to satisfy min_length.",
            "job_type": "freelance",
        },
    )
    assert response.status_code == 422
