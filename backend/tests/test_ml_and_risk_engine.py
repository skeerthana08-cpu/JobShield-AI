import pytest

from app.ml.predictor import predict_job
from app.ml.preprocess import clean_text
from app.risk_engine.pattern_detector import detect_suspicious_patterns
from app.risk_engine.risk_assessor import assess_job_risk


pytestmark = pytest.mark.baseline


# ---------------------------------------------------------------------------
# Preprocessing
# ---------------------------------------------------------------------------

def test_clean_text_normalizes_urls_emails_html_and_punctuation():
    raw = "<p>Apply at https://jobs.example.com or hr@example.com! Great, role.</p>"
    cleaned = clean_text(raw)
    assert cleaned == "apply at or great role"


def test_clean_text_handles_non_string():
    assert clean_text(None) == ""
    assert clean_text(12345) == ""


# ---------------------------------------------------------------------------
# Real ML Artifact Baseline Inference (Read-Only against existing .pkl files)
# ---------------------------------------------------------------------------

@pytest.mark.ml
def test_real_ml_model_predicts_genuine_posting():
    description = (
        "Software developer intern position building Python and React web "
        "applications with code reviews, engineering mentorship, and Agile sprints."
    )
    result = predict_job(description)

    assert set(result.keys()) == {"prediction", "confidence_score"}
    assert result["prediction"] in {"0", "1"}
    assert result["prediction"] == "0"
    assert isinstance(result["confidence_score"], float)
    assert 0.0 <= result["confidence_score"] <= 100.0


@pytest.mark.ml
def test_real_ml_model_returns_valid_structure_for_scam_like_text():
    description = (
        "Data entry clerk work from home earn $5000 weekly no experience required. "
        "Send registration fee and bank details immediately for guaranteed job."
    )
    result = predict_job(description)

    assert result["prediction"] in {"0", "1"}
    assert isinstance(result["confidence_score"], float)
    assert 0.0 <= result["confidence_score"] <= 100.0


# ---------------------------------------------------------------------------
# Suspicious Pattern Detection
# ---------------------------------------------------------------------------

def test_pattern_detector_identifies_all_four_categories():
    text = (
        "Urgent hiring with limited seats! Pay registration fee before joining "
        "for a 100% placement guaranteed job. Send Aadhaar and share bank details."
    )
    result = detect_suspicious_patterns(text)

    assert result["pattern_count"] == 4
    assert set(result["suspicious_patterns"]) == {
        "payment_required",
        "guaranteed_job",
        "urgency_pressure",
        "personal_information",
    }


def test_pattern_detector_respects_negation_in_same_sentence():
    text = (
        "We offer paid internships. There is no registration fee and we never "
        "ask for an upfront payment."
    )
    result = detect_suspicious_patterns(text)

    assert result["pattern_count"] == 0
    assert result["suspicious_patterns"] == []


def test_pattern_detector_does_not_leak_negation_across_sentences():
    text = "No experience is needed. Pay registration fee to confirm your slot."
    result = detect_suspicious_patterns(text)

    assert "payment_required" in result["suspicious_patterns"]


# ---------------------------------------------------------------------------
# Composite Risk Score Calculation (Mocked ML & Company Verification)
# ---------------------------------------------------------------------------

def test_assess_job_risk_low_risk_clean_job(
    mock_ml_predictor, mock_company_verification_pass
):
    result = assess_job_risk(
        description="Backend engineer role building REST APIs with automated tests.",
        website_url="https://example.com",
        recruiter_email="hr@example.com",
        careers_url="https://example.com/careers",
        job_title="Backend Engineer",
    )

    assert result["risk_score"] == 0
    assert result["risk_level"] == "Low"
    assert result["ml_prediction"]["prediction"] == "0"
    assert result["pattern_analysis"]["pattern_count"] == 0
    assert result["warnings"] == []


def test_assess_job_risk_high_risk_capped_at_100(monkeypatch):
    monkeypatch.setattr(
        "app.risk_engine.risk_assessor.predict_job",
        lambda _desc: {"prediction": "1", "confidence_score": 95.0},
    )
    monkeypatch.setattr(
        "app.risk_engine.risk_assessor.verify_company",
        lambda **_kwargs: {
            "website_verification": {"status": "unreachable", "status_code": 500},
            "domain_verification": {"status": "inactive"},
            "email_verification": {"status": "mismatch"},
            "careers_verification": {"status": "job_title_not_found"},
        },
    )

    # ML(40) + 4 patterns capped(60) + HTTP error(5) + inactive domain(15) + email mismatch(10) = 130 -> capped at 100
    result = assess_job_risk(
        description=(
            "Urgent hiring! Pay registration fee for guaranteed job. "
            "Send Aadhaar immediately."
        ),
        website_url="https://bad-example.invalid",
        recruiter_email="scammer@gmail.com",
        careers_url="https://bad-example.invalid/careers",
        job_title="Data Entry",
    )

    assert result["risk_score"] == 100
    assert result["risk_level"] == "High"
    assert "ML model identified the job as potentially fake" in result["warnings"]
    assert "Company website returned an HTTP error" in result["warnings"]
    assert "Company domain does not exist" in result["warnings"]
    assert "Recruiter email domain does not match company website" in result["warnings"]
    assert "Job title was not found on the provided careers page" in result["warnings"]


def test_assess_job_risk_medium_threshold(monkeypatch):
    monkeypatch.setattr(
        "app.risk_engine.risk_assessor.predict_job",
        lambda _desc: {"prediction": "0", "confidence_score": 80.0},
    )
    monkeypatch.setattr(
        "app.risk_engine.risk_assessor.verify_company",
        lambda **_kwargs: {
            "website_verification": {"status": "accessible", "status_code": 200},
            "domain_verification": {"status": "active"},
            "email_verification": {"status": "mismatch"},
            "careers_verification": None,
        },
    )

    # 1 pattern (20) + email mismatch (10) = 30 -> Medium (25 <= score < 50)
    result = assess_job_risk(
        description="Apply immediately! Great opportunity for fresh graduates.",
        website_url="https://example.com",
        recruiter_email="hr@gmail.com",
    )

    assert result["risk_score"] == 30
    assert result["risk_level"] == "Medium"


@pytest.mark.known_bug
@pytest.mark.xfail(
    strict=True,
    reason="risk_assessor.py checks careers status 'unreachable'/'unknown', but careers_checker.py returns 'unable_to_check'",
)
def test_assess_job_risk_warns_when_careers_status_is_unable_to_check(monkeypatch):
    monkeypatch.setattr(
        "app.risk_engine.risk_assessor.predict_job",
        lambda _desc: {"prediction": "0", "confidence_score": 90.0},
    )
    monkeypatch.setattr(
        "app.risk_engine.risk_assessor.verify_company",
        lambda **_kwargs: {
            "website_verification": {"status": "accessible", "status_code": 200},
            "domain_verification": {"status": "active"},
            "email_verification": None,
            "careers_verification": {
                "status": "unable_to_check",
                "message": "Careers page blocked automated access",
            },
        },
    )

    result = assess_job_risk(
        description="Software developer role working on backend microservices.",
        website_url="https://example.com",
        careers_url="https://example.com/careers",
        job_title="Software Developer",
    )

    assert any("careers" in warning.lower() for warning in result["warnings"])


@pytest.mark.known_bug
@pytest.mark.xfail(
    strict=True,
    reason="assess_job_risk() passes only description to predict_job(), omitting job_title used during training",
)
def test_assess_job_risk_includes_job_title_in_ml_input(monkeypatch):
    captured = {}

    def _spy_predict(text: str):
        captured["text"] = text
        return {"prediction": "0", "confidence_score": 90.0}

    monkeypatch.setattr("app.risk_engine.risk_assessor.predict_job", _spy_predict)

    assess_job_risk(
        description="Build reliable cloud APIs with Python and automated testing.",
        job_title="Senior Platform Engineer",
    )

    assert "Senior Platform Engineer" in captured["text"]
