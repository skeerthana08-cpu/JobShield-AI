import io
import os
from pathlib import Path
from unittest.mock import MagicMock

import fitz
from PIL import Image
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# ---------------------------------------------------------------------------
# Explicit dummy test environment configuration BEFORE importing app modules.
# OS environment variables take precedence over backend/.env in pydantic-settings,
# ensuring pytest never connects to MySQL or uses real .env credentials.
# ---------------------------------------------------------------------------
BACKEND_DIR = Path(__file__).resolve().parents[1]

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["JWT_SECRET_KEY"] = "pytest-only-dummy-jwt-secret-key-not-for-production"
os.environ["JWT_ALGORITHM"] = "HS256"
os.environ["JWT_ACCESS_TOKEN_EXPIRE_MINUTES"] = "60"
os.environ["CORS_ORIGINS"] = "http://localhost:5173"
os.environ["MODEL_ARTIFACTS_DIR"] = str(BACKEND_DIR / "ml" / "model_artifacts")

from app.core.security import create_access_token, hash_password  # noqa: E402
from app.database.connection import Base, get_db  # noqa: E402
import app.models  # noqa: E402, F401 - register all SQLAlchemy models on Base.metadata
from app.main import app  # noqa: E402
from app.models.user import User, UserRole  # noqa: E402


@pytest.fixture()
def db_engine():
    """Create a fresh isolated in-memory SQLite engine per test."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    try:
        yield engine
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def db_session(db_engine):
    """Provide a clean SQLAlchemy session bound to the isolated SQLite DB."""
    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=db_engine,
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_session):
    """Provide a FastAPI TestClient using the isolated SQLite session."""

    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture()
def student_user(db_session):
    """Create an active student user in the test database."""
    user = User(
        full_name="Test Student",
        email="student@example.com",
        hashed_password=hash_password("StudentPass123!"),
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture()
def second_student_user(db_session):
    """Create a second active student user for ownership isolation tests."""
    user = User(
        full_name="Second Student",
        email="student2@example.com",
        hashed_password=hash_password("StudentPass123!"),
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture()
def admin_user(db_session):
    """Create an active admin user in the test database."""
    user = User(
        full_name="Test Admin",
        email="admin@example.com",
        hashed_password=hash_password("AdminPass123!"),
        role=UserRole.ADMIN,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture()
def student_headers(student_user):
    token = create_access_token(subject=str(student_user.id))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def second_student_headers(second_student_user):
    token = create_access_token(subject=str(second_student_user.id))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def admin_headers(admin_user):
    token = create_access_token(subject=str(admin_user.id))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def mock_ml_predictor(monkeypatch):
    """Mock ML inference inside risk_assessor for deterministic API tests."""

    def _fake_predict(description: str):
        lower = description.lower()
        if "registration fee" in lower or "guaranteed job" in lower:
            return {"prediction": "1", "confidence_score": 88.5}
        return {"prediction": "0", "confidence_score": 92.0}

    monkeypatch.setattr(
        "app.risk_engine.risk_assessor.predict_job",
        _fake_predict,
    )
    return _fake_predict


@pytest.fixture()
def mock_company_verification_pass(monkeypatch):
    """Mock verify_company inside risk_assessor so no real HTTP/DNS occurs."""

    def _fake_verify(
        website_url=None,
        recruiter_email=None,
        careers_url=None,
        job_title=None,
    ):
        return {
            "website_verification": {
                "status": "accessible" if website_url else "not_provided",
                "status_code": 200 if website_url else None,
                "final_url": website_url,
                "message": "Company website is accessible"
                if website_url
                else "Company website was not provided",
            },
            "domain_verification": {
                "status": "active" if website_url else "not_provided",
                "domain": "example.com" if website_url else None,
                "ip_addresses": ["93.184.216.34"] if website_url else [],
                "email_dns_status": "configured" if website_url else None,
                "mail_servers": ["mail.example.com."] if website_url else [],
                "message": "Domain DNS checks completed",
            },
            "email_verification": (
                {
                    "status": "match",
                    "domain_match": True,
                    "website_domain": "example.com",
                    "email_domain": recruiter_email.split("@")[-1].lower(),
                    "mx_status": "configured",
                    "mail_servers": ["mail.example.com."],
                    "message": "Email domain matches company website",
                }
                if recruiter_email and website_url
                else None
            ),
            "careers_verification": (
                {
                    "status": "job_title_found",
                    "careers_url": careers_url,
                    "job_title": job_title,
                    "message": "Job title found on the careers page",
                }
                if careers_url
                else None
            ),
        }

    monkeypatch.setattr(
        "app.risk_engine.risk_assessor.verify_company",
        _fake_verify,
    )
    return _fake_verify


@pytest.fixture()
def fake_http_response_factory():
    """Factory for mocked requests.Response objects."""

    def _make(
        status_code: int = 200,
        url: str = "https://example.com",
        text: str = "<html><body>OK</body></html>",
        content_type: str = "text/html; charset=utf-8",
    ):
        response = MagicMock()
        response.status_code = status_code
        response.url = url
        response.text = text
        response.headers = {"Content-Type": content_type}
        return response

    return _make


@pytest.fixture()
def sample_png_bytes():
    """Generate minimal valid in-memory PNG bytes."""
    image = Image.new("RGB", (120, 40), color="white")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.fixture()
def sample_text_pdf_bytes():
    """Generate an in-memory text PDF with >20 characters."""
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text(
        (72, 72),
        "Software Engineer Intern role building Python and React apps.",
    )
    data = doc.tobytes()
    doc.close()
    return data


@pytest.fixture()
def sample_scanned_pdf_bytes():
    """Generate an in-memory PDF with no selectable text (<20 chars) to trigger OCR."""
    doc = fitz.open()
    doc.new_page()
    data = doc.tobytes()
    doc.close()
    return data
