import socket
from unittest.mock import MagicMock

import dns.exception
import dns.resolver
import pytest
import requests

from app.company_verification.careers_checker import check_careers_page
from app.company_verification.company_checker import verify_company
from app.company_verification.domain_checker import check_domain
from app.company_verification.email_checker import check_company_email
from app.company_verification.url_security import (
    _PinnedIPHTTPAdapter,
    safe_http_get,
    validate_and_resolve_url,
)
from app.company_verification.website_checker import check_company_website


pytestmark = pytest.mark.baseline


def _mock_dns(monkeypatch, mapping: dict[str, list[str]]):
    """Patch socket.getaddrinfo in url_security with deterministic IP lists."""

    def _fake_getaddrinfo(host, port, *_args, **_kwargs):
        ips = mapping.get(host)
        if ips is None:
            raise socket.gaierror(f"Mock DNS failure for {host}")
        results = []
        for ip in ips:
            family = socket.AF_INET6 if ":" in ip else socket.AF_INET
            sockaddr = (ip, port, 0, 0) if family == socket.AF_INET6 else (ip, port)
            results.append((family, socket.SOCK_STREAM, 6, "", sockaddr))
        return results

    monkeypatch.setattr(
        "app.company_verification.url_security.socket.getaddrinfo",
        _fake_getaddrinfo,
    )


def _make_redirect_response(status_code: int, url: str, location: str):
    response = MagicMock()
    response.status_code = status_code
    response.url = url
    response.text = ""
    response.headers = {"Location": location}
    return response


# ---------------------------------------------------------------------------
# 8. Website & Domain Verification (Mocked HTTP & DNS)
# ---------------------------------------------------------------------------

def test_website_checker_not_provided_and_invalid():
    assert check_company_website(None)["status"] == "not_provided"
    assert check_company_website("ftp://example.com")["status"] == "invalid"
    assert check_company_website("file:///etc/passwd")["status"] == "invalid"
    assert check_company_website("javascript:alert(1)")["status"] == "invalid"
    assert check_company_website("not-a-url")["status"] == "invalid"


def test_website_checker_statuses(monkeypatch, fake_http_response_factory):
    _mock_dns(monkeypatch, {"example.com": ["93.184.216.34"]})

    monkeypatch.setattr(
        "app.company_verification.url_security.requests.Session.get",
        lambda *_args, **_kwargs: fake_http_response_factory(
            status_code=200, url="https://www.example.com/"
        ),
    )
    ok = check_company_website("https://example.com")
    assert ok["status"] == "accessible"
    assert ok["status_code"] == 200

    monkeypatch.setattr(
        "app.company_verification.url_security.requests.Session.get",
        lambda *_args, **_kwargs: fake_http_response_factory(status_code=403),
    )
    assert check_company_website("https://example.com")["status"] == "blocked"

    monkeypatch.setattr(
        "app.company_verification.url_security.requests.Session.get",
        lambda *_args, **_kwargs: fake_http_response_factory(status_code=503),
    )
    assert check_company_website("https://example.com")["status"] == "unreachable"

    def _raise_timeout(*_args, **_kwargs):
        raise requests.Timeout("timed out")

    monkeypatch.setattr(
        "app.company_verification.url_security.requests.Session.get",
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


def test_verify_company_email_without_website():
    result = verify_company(website_url=None, recruiter_email="hr@gmail.com")
    assert result["email_verification"]["status"] == "temporarily_disabled"


# ---------------------------------------------------------------------------
# 10. Careers-Page Verification (Mocked HTTP & DNS)
# ---------------------------------------------------------------------------

def test_careers_checker_finds_and_misses_job_title(
    monkeypatch, fake_http_response_factory
):
    _mock_dns(monkeypatch, {"example.com": ["93.184.216.34"]})
    html = """
    <html>
      <head><style>.hidden{}</style><script>const x = "Fake Title";</script></head>
      <body><h1>Open Roles</h1><p>Software Developer - Intern</p></body>
    </html>
    """
    monkeypatch.setattr(
        "app.company_verification.url_security.requests.Session.get",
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
    _mock_dns(monkeypatch, {"example.com": ["93.184.216.34"]})
    monkeypatch.setattr(
        "app.company_verification.url_security.requests.Session.get",
        lambda *_args, **_kwargs: fake_http_response_factory(
            status_code=200,
            content_type="application/pdf",
        ),
    )
    non_html = check_careers_page("https://example.com/careers.pdf", "Engineer")
    assert non_html["status"] == "unable_to_check"

    monkeypatch.setattr(
        "app.company_verification.url_security.requests.Session.get",
        lambda *_args, **_kwargs: fake_http_response_factory(status_code=403),
    )
    blocked = check_careers_page("https://example.com/careers", "Engineer")
    assert blocked["status"] == "unable_to_check"
    assert blocked["status_code"] == 403


# ---------------------------------------------------------------------------
# SSRF, DNS Rebinding & Redirect Protection Tests
# ---------------------------------------------------------------------------

def test_website_checker_blocks_ssrf_loopback(monkeypatch, fake_http_response_factory):
    called = False

    def _spy_get(*_args, **_kwargs):
        nonlocal called
        called = True
        return fake_http_response_factory(status_code=200)

    monkeypatch.setattr(
        "app.company_verification.url_security.requests.Session.get",
        _spy_get,
    )

    result = check_company_website("http://127.0.0.1:8000/health")
    assert called is False
    assert result["status"] == "invalid"


def test_careers_checker_blocks_ssrf_metadata(monkeypatch, fake_http_response_factory):
    called = False

    def _spy_get(*_args, **_kwargs):
        nonlocal called
        called = True
        return fake_http_response_factory(status_code=200)

    monkeypatch.setattr(
        "app.company_verification.url_security.requests.Session.get",
        _spy_get,
    )

    result = check_careers_page(
        "http://169.254.169.254/latest/meta-data/",
        "Cloud Engineer",
    )
    assert called is False
    assert result["status"] == "invalid"


@pytest.mark.parametrize(
    "unsafe_url",
    [
        "http://127.0.0.1/",
        "http://127.0.1.1:8080/admin",
        "http://localhost:8000/docs",
        "http://sub.localhost/api",
        "http://10.0.0.1/",
        "http://172.16.5.4/",
        "http://192.168.1.1/",
        "http://100.64.0.1/",
        "http://169.254.169.254/latest/meta-data/",
        "http://0.0.0.0/",
        "http://224.0.0.1/",
        "http://240.0.0.1/",
        "http://[::1]/",
        "http://[fc00::1]/",
        "http://[fd12:3456:789a::1]/",
        "http://[fe80::1]/",
        "http://[::ffff:127.0.0.1]/",
        "http://[::ffff:169.254.169.254]/",
        "ftp://example.com/jobs",
        "file:///etc/passwd",
        "javascript:alert(1)",
        "https://user:pass@example.com/",
        "https://token@example.com/careers",
    ],
)
    
def test_ssrf_blocks_unsafe_ips_schemes_and_credentials(
    unsafe_url, monkeypatch, fake_http_response_factory
):
    called = False

    def _spy_get(*_args, **_kwargs):
        nonlocal called
        called = True
        return fake_http_response_factory(status_code=200)

    monkeypatch.setattr(
        "app.company_verification.url_security.requests.Session.get",
        _spy_get,
    )
    _mock_dns(monkeypatch, {"localhost": ["127.0.0.1"], "sub.localhost": ["127.0.0.1"]})

    assert check_company_website(unsafe_url)["status"] == "invalid"
    assert check_careers_page(unsafe_url, "Engineer")["status"] == "invalid"
    assert called is False


@pytest.mark.parametrize(
    "resolved_ips",
    [
        ["127.0.0.1"],
        ["10.20.30.40"],
        ["172.31.255.1"],
        ["192.168.0.10"],
        ["169.254.169.254"],
        ["::1"],
        ["fd00::1"],
        ["93.184.216.34", "10.0.0.1"],
        ["93.184.216.34", "169.254.169.254"],
        ["2606:2800:220:1:248:1893:25c8:1946", "fe80::1"],
    ],
)
def test_hostname_resolving_to_private_or_mixed_ips_is_rejected(
    resolved_ips, monkeypatch, fake_http_response_factory
):
    called = False

    def _spy_get(*_args, **_kwargs):
        nonlocal called
        called = True
        return fake_http_response_factory(status_code=200)

    monkeypatch.setattr(
        "app.company_verification.url_security.requests.Session.get",
        _spy_get,
    )
    _mock_dns(monkeypatch, {"rebind.example.com": resolved_ips})

    website_res = check_company_website("https://rebind.example.com")
    careers_res = check_careers_page("https://rebind.example.com/careers", "Engineer")

    assert website_res["status"] == "invalid"
    assert careers_res["status"] == "invalid"
    assert called is False


def test_public_hostname_validation_pins_ip_and_preserves_host_and_sni(monkeypatch):
    dns_calls = 0

    def _counting_getaddrinfo(host, port, *_args, **_kwargs):
        nonlocal dns_calls
        dns_calls += 1
        assert host == "careers.example.com"
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))]

    monkeypatch.setattr(
        "app.company_verification.url_security.socket.getaddrinfo",
        _counting_getaddrinfo,
    )

    captured = {}

    def _fake_session_get(self, url, **kwargs):
        captured["url"] = url
        captured["headers"] = kwargs.get("headers")
        captured["allow_redirects"] = kwargs.get("allow_redirects")
        captured["trust_env"] = self.trust_env
        adapter = self.get_adapter(url)
        captured["adapter"] = adapter
        req = requests.Request("GET", url, headers=kwargs.get("headers")).prepare()
        host_params, pool_kwargs = adapter.build_connection_pool_key_attributes(
            req, True, None
        )
        captured["host_params"] = host_params
        captured["pool_kwargs"] = pool_kwargs

        resp = MagicMock()
        resp.status_code = 200
        resp.url = url
        resp.headers = {"Content-Type": "text/html"}
        resp.text = "<html><body><h1>Backend Developer</h1></body></html>"
        return resp

    monkeypatch.setattr(
        "app.company_verification.url_security.requests.Session.get",
        _fake_session_get,
    )

    res = check_careers_page("https://careers.example.com/jobs", "Backend Developer")

    assert res["status"] == "job_title_found"
    assert dns_calls == 1
    assert captured["allow_redirects"] is False
    assert captured["trust_env"] is False
    assert captured["headers"]["Host"] == "careers.example.com"
    assert isinstance(captured["adapter"], _PinnedIPHTTPAdapter)
    assert captured["host_params"]["host"] == "93.184.216.34"
    assert captured["pool_kwargs"]["server_hostname"] == "careers.example.com"
    assert captured["pool_kwargs"]["assert_hostname"] == "careers.example.com"


@pytest.mark.parametrize(
    "redirect_target",
    [
        "http://127.0.0.1:8000/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5/internal",
        "http://[::1]/",
        "file:///etc/passwd",
        "https://user:pass@example.com/secret",
        "https://evil-internal.example/admin",
    ],
)
def test_unsafe_redirect_destination_is_blocked_before_following(
    redirect_target, monkeypatch
):
    _mock_dns(
        monkeypatch,
        {
            "example.com": ["93.184.216.34"],
            "evil-internal.example": ["192.168.10.20"],
        },
    )
    requested_urls = []

    def _fake_session_get(_self, url, **_kwargs):
        requested_urls.append(url)
        return _make_redirect_response(302, url, redirect_target)

    monkeypatch.setattr(
        "app.company_verification.url_security.requests.Session.get",
        _fake_session_get,
    )

    website_res = check_company_website("https://example.com")
    careers_res = check_careers_page("https://example.com/careers", "Engineer")

    assert website_res["status"] == "invalid"
    assert careers_res["status"] == "invalid"
    assert requested_urls == ["https://example.com", "https://example.com/careers"]


def test_safe_redirects_validated_and_followed(monkeypatch, fake_http_response_factory):
    _mock_dns(
        monkeypatch,
        {
            "example.com": ["93.184.216.34"],
            "www.example.com": ["93.184.216.35"],
        },
    )
    requested_urls = []

    def _fake_session_get(_self, url, **kwargs):
        assert kwargs["allow_redirects"] is False
        requested_urls.append(url)
        if url == "https://example.com":
            return _make_redirect_response(301, url, "https://www.example.com/careers")
        return fake_http_response_factory(
            status_code=200,
            url=url,
            text="<html><body>Software Engineer</body></html>",
        )

    monkeypatch.setattr(
        "app.company_verification.url_security.requests.Session.get",
        _fake_session_get,
    )

    website_res = check_company_website("https://example.com")
    assert website_res["status"] == "accessible"
    assert website_res["final_url"] == "https://www.example.com/careers"

    careers_res = check_careers_page("https://example.com", "Software Engineer")
    assert careers_res["status"] == "job_title_found"
    assert careers_res["careers_url"] == "https://www.example.com/careers"
    assert requested_urls == [
        "https://example.com",
        "https://www.example.com/careers",
        "https://example.com",
        "https://www.example.com/careers",
    ]


def test_redirect_limit_enforced(monkeypatch):
    _mock_dns(monkeypatch, {"loop.example.com": ["93.184.216.34"]})
    hops = 0

    def _fake_session_get(_self, url, **_kwargs):
        nonlocal hops
        hops += 1
        return _make_redirect_response(302, url, f"https://loop.example.com/step/{hops}")

    monkeypatch.setattr(
        "app.company_verification.url_security.requests.Session.get",
        _fake_session_get,
    )

    res = check_company_website("https://loop.example.com/start")
    assert res["status"] == "unreachable"
    assert hops == 6  # initial request + 5 redirects max


def test_validate_and_resolve_url_rejects_dns_failure(monkeypatch):
    _mock_dns(monkeypatch, {})
    with pytest.raises(OSError):
        validate_and_resolve_url("https://missing.example.invalid")


def test_safe_http_get_rejects_empty_redirect_limit(monkeypatch):
    _mock_dns(monkeypatch, {"example.com": ["93.184.216.34"]})
    monkeypatch.setattr(
        "app.company_verification.url_security.requests.Session.get",
        lambda _self, url, **_kw: _make_redirect_response(
            302, url, "https://example.com/next"
        ),
    )
    with pytest.raises(requests.TooManyRedirects):
        safe_http_get("https://example.com", max_redirects=0)


# ---------------------------------------------------------------------------
# Remaining Known Bug (Out of Scope for SSRF Task 1)
# ---------------------------------------------------------------------------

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
