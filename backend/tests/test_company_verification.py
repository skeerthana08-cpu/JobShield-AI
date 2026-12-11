from unittest.mock import MagicMock

import dns.exception
import dns.resolver
import pytest
import requests

from app.company_verification.careers_checker import check_careers_page
from app.company_verification.company_checker import verify_company
from app.company_verification.domain_checker import check_domain
from app.company_verification.email_checker import check_company_email
from app.company_verification.website_checker import check_company_website


pytestmark = pytest.mark.baseline


# ---------------------------------------------------------------------------
# 8. Website & Domain Verification (Mocked HTTP & DNS)
# ---------------------------------------------------------------------------

def test_website_checker_not_provided_and_invalid():
    assert check_company_website(None)["status"] == "not_provided"
    assert check_company_website("ftp://example.com")["status"] == "invalid"
    assert check_company_website("not-a-url")["status"] == "invalid"


def test_website_checker_statuses(monkeypatch, fake_http_response_factory):
    monkeypatch.setattr(
        "app.company_verification.website_checker.requests.get",
        lambda *_args, **_kwargs: fake_http_response_factory(
            status_code=200, url="https://www.example.com/"
        ),
    )
    ok = check_company_website("https://example.com")
    assert ok["status"] == "accessible"
    assert ok["status_code"] == 200

    monkeypatch.setattr(
        "app.company_verification.website_checker.requests.get",
        lambda *_args, **_kwargs: fake_http_response_factory(status_code=403),
    )
    assert check_company_website("https://example.com")["status"] == "blocked"

    monkeypatch.setattr(
        "app.company_verification.website_checker.requests.get",
        lambda *_args, **_kwargs: fake_http_response_factory(status_code=503),
    )
    assert check_company_website("https://example.com")["status"] == "unreachable"

    def _raise_timeout(*_args, **_kwargs):
        raise requests.Timeout("timed out")

    monkeypatch.setattr(
        "app.company_verification.website_checker.requests.get",
        _raise_timeout,
    )
    assert check_company_website("https://example.com")["status"] == "unknown"


def test_domain_checker_active_with_mx(monkeypatch):
    a_record = MagicMock()
    a_record.to_text.return_value = "93.184.216.34"

    mx_record = MagicMock()
    mx_record.exchange.to_text.return_value = "mail.example.com."

    fake_resolver = MagicMock()

    def _resolve(_domain, record_type):
        if record_type == "A":
            return [a_record]
        if record_type == "MX":
            return [mx_record]
        raise AssertionError(f"Unexpected record type: {record_type}")

    fake_resolver.resolve.side_effect = _resolve
    monkeypatch.setattr(
        "app.company_verification.domain_checker.dns.resolver.Resolver",
        lambda: fake_resolver,
    )

    result = check_domain("https://www.example.com/jobs")
    assert result["status"] == "active"
    assert result["domain"] == "example.com"
    assert result["ip_addresses"] == ["93.184.216.34"]
    assert result["email_dns_status"] == "configured"
    assert result["mail_servers"] == ["mail.example.com."]


def test_domain_checker_nxdomain_and_timeout(monkeypatch):
    fake_resolver = MagicMock()
    fake_resolver.resolve.side_effect = dns.resolver.NXDOMAIN()
    monkeypatch.setattr(
        "app.company_verification.domain_checker.dns.resolver.Resolver",
        lambda: fake_resolver,
    )

    inactive = check_domain("https://nonexistent.invalid")
    assert inactive["status"] == "inactive"

    fake_resolver.resolve.side_effect = dns.exception.Timeout()
    timed_out = check_domain("https://slow.example.com")
    assert timed_out["status"] == "unknown"
    assert timed_out["email_dns_status"] == "unknown"


# ---------------------------------------------------------------------------
# 9. Recruiter Email Verification (Mocked DNS)
# ---------------------------------------------------------------------------

def test_email_checker_match_mismatch_and_invalid(monkeypatch):
    assert check_company_email("https://example.com", "invalid-email")["status"] == "invalid"
    assert check_company_email("invalid-url", "hr@example.com")["status"] == "invalid"

    mx_record = MagicMock()
    mx_record.exchange.to_text.return_value = "mx.example.com."
    fake_resolver = MagicMock()
    fake_resolver.resolve.return_value = [mx_record]
    monkeypatch.setattr(
        "app.company_verification.email_checker.dns.resolver.Resolver",
        lambda: fake_resolver,
    )

    match_res = check_company_email("https://www.example.com", "HR@example.com")
    assert match_res["status"] == "match"
    assert match_res["domain_match"] is True
    assert match_res["mx_status"] == "configured"

    mismatch_res = check_company_email("https://example.com", "recruiter@gmail.com")
    assert mismatch_res["status"] == "mismatch"
    assert mismatch_res["domain_match"] is False


def test_verify_company_email_without_website(monkeypatch, fake_http_response_factory):
    monkeypatch.setattr(
        "app.company_verification.website_checker.requests.get",
        lambda *_args, **_kwargs: fake_http_response_factory(status_code=200),
    )
    result = verify_company(website_url=None, recruiter_email="hr@gmail.com")
    assert result["email_verification"]["status"] == "unable_to_verify"


# ---------------------------------------------------------------------------
# 10. Careers-Page Verification (Mocked HTTP)
# ---------------------------------------------------------------------------

def test_careers_checker_finds_and_misses_job_title(
    monkeypatch, fake_http_response_factory
):
    html = """
    <html>
      <head><style>.hidden{}</style><script>const x = "Fake Title";</script></head>
      <body><h1>Open Roles</h1><p>Software Developer - Intern</p></body>
    </html>
    """
    monkeypatch.setattr(
        "app.company_verification.careers_checker.requests.get",
        lambda *_args, **_kwargs: fake_http_response_factory(
            status_code=200,
            url="https://example.com/careers",
            text=html,
        ),
    )

    found = check_careers_page("https://example.com/careers", "Software Developer Intern")
    assert found["status"] == "job_title_found"

    not_found = check_careers_page("https://example.com/careers", "Data Scientist")
    assert not_found["status"] == "job_title_not_found"


def test_careers_checker_handles_non_html_and_http_errors(
    monkeypatch, fake_http_response_factory
):
    monkeypatch.setattr(
        "app.company_verification.careers_checker.requests.get",
        lambda *_args, **_kwargs: fake_http_response_factory(
            status_code=200,
            content_type="application/pdf",
        ),
    )
    non_html = check_careers_page("https://example.com/careers.pdf", "Engineer")
    assert non_html["status"] == "unable_to_check"

    monkeypatch.setattr(
        "app.company_verification.careers_checker.requests.get",
        lambda *_args, **_kwargs: fake_http_response_factory(status_code=403),
    )
    blocked = check_careers_page("https://example.com/careers", "Engineer")
    assert blocked["status"] == "unable_to_check"
    assert blocked["status_code"] == 403


# ---------------------------------------------------------------------------
# Known Bugs & Future Security Improvements (SSRF, Subdomain Email)
# ---------------------------------------------------------------------------

@pytest.mark.security_gap
@pytest.mark.xfail(
    strict=True,
    reason="website_checker.py does not block SSRF loopback/private IP targets before calling requests.get",
)
def test_website_checker_blocks_ssrf_loopback(monkeypatch, fake_http_response_factory):
    called = False

    def _spy_get(*_args, **_kwargs):
        nonlocal called
        called = True
        return fake_http_response_factory(status_code=200)

    monkeypatch.setattr(
        "app.company_verification.website_checker.requests.get",
        _spy_get,
    )

    result = check_company_website("http://127.0.0.1:8000/health")
    assert called is False
    assert result["status"] == "invalid"


@pytest.mark.security_gap
@pytest.mark.xfail(
    strict=True,
    reason="careers_checker.py does not block SSRF cloud metadata/private IP targets before calling requests.get",
)
def test_careers_checker_blocks_ssrf_metadata(monkeypatch, fake_http_response_factory):
    called = False

    def _spy_get(*_args, **_kwargs):
        nonlocal called
        called = True
        return fake_http_response_factory(status_code=200)

    monkeypatch.setattr(
        "app.company_verification.careers_checker.requests.get",
        _spy_get,
    )

    result = check_careers_page(
        "http://169.254.169.254/latest/meta-data/",
        "Cloud Engineer",
    )
    assert called is False
    assert result["status"] == "invalid"


@pytest.mark.known_bug
@pytest.mark.xfail(
    strict=True,
    reason="email_checker.py uses exact string equality and rejects valid corporate subdomains",
)
def test_email_checker_accepts_corporate_subdomain(monkeypatch):
    mx_record = MagicMock()
    mx_record.exchange.to_text.return_value = "mx.company.com."
    fake_resolver = MagicMock()
    fake_resolver.resolve.return_value = [mx_record]
    monkeypatch.setattr(
        "app.company_verification.email_checker.dns.resolver.Resolver",
        lambda: fake_resolver,
    )

    result = check_company_email("https://company.com", "hr@careers.company.com")
    assert result["status"] == "match"
