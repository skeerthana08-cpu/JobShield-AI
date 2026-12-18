
import ipaddress
import socket
import re
import unicodedata
from html.parser import HTMLParser
from urllib.parse import urlparse

import dns.resolver
import dns.exception
import requests


TIMEOUT = 8
MAX_PAGE_BYTES = 512_000
USER_AGENT = "JobShieldAI-CompanyVerification/1.0"


class PageMetadataParser(HTMLParser):
    """Extract basic identity information from an HTML page."""

    def __init__(self):
        super().__init__()
        self.title_parts = []
        self.meta_values = []
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)

        if tag.lower() == "title":
            self.in_title = True

        if tag.lower() == "meta":
            key = (
                attrs.get("property")
                or attrs.get("name")
                or ""
            ).lower()

            value = (attrs.get("content") or "").strip()

            if key in (
                "description",
                "og:site_name",
                "og:title",
                "application-name"
            ) and value:
                self.meta_values.append(value)

    def handle_endtag(self, tag):
        if tag.lower() == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title and data.strip():
            self.title_parts.append(data.strip())

    def get_metadata(self):
        values = []

        title = " ".join(self.title_parts).strip()

        if title:
            values.append(title)

        values.extend(self.meta_values)

        # Remove duplicates while preserving order.
        return list(dict.fromkeys(values))


def normalize_url(value):
    if not value:
        return None

    value = value.strip()

    if not value:
        return None

    if "://" not in value:
        value = "https://" + value

    parsed = urlparse(value)

    try:
        valid_port = parsed.port in (None, 80, 443)
    except ValueError:
        return None

    if (
        parsed.scheme not in ("http", "https")
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or not valid_port
    ):
        return None

    return value


def get_hostname(value):
    normalized = normalize_url(value)

    if not normalized:
        return None

    return urlparse(normalized).hostname.lower().rstrip(".")


def is_public_hostname(hostname):
    """Reject local, private and non-public network destinations."""
    try:
        addresses = socket.getaddrinfo(
            hostname, None, type=socket.SOCK_STREAM
        )

        if not addresses:
            return False

        for address in addresses:
            ip = ipaddress.ip_address(address[4][0])

            if not ip.is_global:
                return False

        return True

    except (OSError, ValueError):
        return False


def check_domain(hostname):
    result = {
        "status": "unknown",
        "domain": hostname,
        "ip_addresses": [],
        "message": "Domain lookup could not be completed."
    }

    if not hostname:
        result["message"] = "No website or email domain was provided."
        return result

    resolver = dns.resolver.Resolver()
    resolver.lifetime = 3

    addresses = []

    try:
        for record_type in ("A", "AAAA"):
            try:
                answers = resolver.resolve(hostname, record_type)

                for answer in answers:
                    addresses.append(answer.to_text())

            except dns.resolver.NoAnswer:
                continue

        result["ip_addresses"] = sorted(set(addresses))

        if addresses:
            result["status"] = "active"
            result["message"] = (
                "Domain resolved to IP address records."
            )
        else:
            result["status"] = "unknown"
            result["message"] = "No A or AAAA records were found."

    except dns.resolver.NXDOMAIN:
        result["status"] = "inactive"
        result["message"] = "The domain does not exist in DNS."

    except (
        dns.exception.Timeout,
        dns.resolver.NoNameservers
    ):
        result["status"] = "unknown"
        result["message"] = (
            "DNS lookup timed out or nameservers were unavailable."
        )

    return result


def check_email(recruiter_email, website_hostname):
    if not recruiter_email:
        return None

    email = recruiter_email.strip().lower()

    if email.count("@") != 1:
        return {
            "status": "invalid",
            "message": "Recruiter email address has an invalid format."
        }

    email_domain = email.rsplit("@", 1)[1]

    if (
        not email_domain
        or "." not in email_domain
        or any(char.isspace() for char in email_domain)
    ):
        return {
            "status": "invalid",
            "message": "Recruiter email domain is invalid."
        }

    result = {
        "status": "unknown",
        "domain": email_domain,
        "email_dns_status": "unknown",
        "mail_servers": [],
        "message": "Email domain could not be fully verified."
    }

    if website_hostname:
        same_domain = (
            email_domain == website_hostname
            or email_domain.endswith("." + website_hostname)
        )

        if not same_domain:
            result["status"] = "mismatch"
            result["message"] = (
                "Recruiter email domain differs from the company website domain."
            )

    resolver = dns.resolver.Resolver()
    resolver.lifetime = 3

    try:
        answers = resolver.resolve(email_domain, "MX")

        result["mail_servers"] = [
            answer.exchange.to_text().rstrip(".")
            for answer in answers
        ]

        result["email_dns_status"] = "mx_found"

        if website_hostname and result["status"] != "mismatch":
            result["status"] = "match"
            result["message"] = (
                "Email domain matches the website domain and has MX records."
            )
        elif not website_hostname:
            result["status"] = "unknown"
            result["message"] = (
                "Email domain has MX records, but company-domain "
                "matching was not possible because no website was provided."
            )

    except dns.resolver.NXDOMAIN:
        result["email_dns_status"] = "domain_not_found"

        if result["status"] != "mismatch":
            result["status"] = "unknown"
            result["message"] = "Recruiter email domain does not resolve."

    except dns.resolver.NoAnswer:
        result["email_dns_status"] = "no_mx_record"

        if result["status"] != "mismatch":
            result["status"] = "unknown"
            result["message"] = "No mail-server MX records were found."

    except (
        dns.exception.Timeout,
        dns.resolver.NoNameservers
    ):
        result["email_dns_status"] = "lookup_failed"

    return result


def company_name_tokens(value):
    """Create meaningful comparison tokens from a company name."""
    if not value:
        return set()

    value = unicodedata.normalize("NFKD", value)
    value = value.encode("ascii", "ignore").decode("ascii")
    value = value.lower()

    tokens = set(re.findall(r"[a-z0-9]+", value))

    generic_words = {
        "private", "limited", "ltd", "pvt", "llp",
        "inc", "incorporated", "company", "co",
        "corporation", "corp", "technologies",
        "technology", "solutions", "services",
        "group", "official"
    }

    return {
        token for token in tokens
        if token not in generic_words and len(token) > 1
    }


def check_company_identity(company_name, page_metadata):
    """
    Compare the supplied company name with public identity metadata.

    This is a consistency check, not proof of legal ownership.
    """

    if not company_name:
        return {
            "status": "not_checked",
            "company_name": None,
            "page_identity": page_metadata,
            "matched_terms": [],
            "message": "Company name was not provided."
        }

    company_tokens = company_name_tokens(company_name)

    if not company_tokens:
        return {
            "status": "inconclusive",
            "company_name": company_name,
            "page_identity": page_metadata,
            "matched_terms": [],
            "message": (
                "There were not enough meaningful company-name terms "
                "to perform a comparison."
            )
        }

    page_tokens = set()

    for value in page_metadata:
        page_tokens.update(company_name_tokens(value))

    if not page_tokens:
        return {
            "status": "inconclusive",
            "company_name": company_name,
            "page_identity": page_metadata,
            "matched_terms": [],
            "message": (
                "The website did not provide enough readable identity "
                "information to compare with the company name."
            )
        }

    matched_terms = sorted(company_tokens.intersection(page_tokens))
    match_ratio = len(matched_terms) / len(company_tokens)

    if match_ratio >= 0.5:
        return {
            "status": "match",
            "company_name": company_name,
            "page_identity": page_metadata,
            "matched_terms": matched_terms,
            "message": (
                "The website's displayed identity contains matching "
                "company-name terms. This is a consistency signal, "
                "not proof that the website belongs to the company."
            )
        }

    if not matched_terms:
        return {
            "status": "mismatch",
            "company_name": company_name,
            "page_identity": page_metadata,
            "matched_terms": [],
            "message": (
                "The website's displayed identity does not match "
                "the supplied company name. The website may belong "
                "to a different organization."
            )
        }

    return {
        "status": "inconclusive",
        "company_name": company_name,
        "page_identity": page_metadata,
        "matched_terms": matched_terms,
        "message": (
            "Some company-name terms matched, but the available "
            "website information is insufficient for a clear comparison."
        )
    }


def check_web_page(url, job_title=None, company_name=None):
    normalized = normalize_url(url)

    if not normalized:
        return {
            "status": "invalid",
            "status_code": None,
            "final_url": None,
            "identity_verification": None,
            "message": "Website URL is invalid."
        }

    hostname = get_hostname(normalized)

    if not is_public_hostname(hostname):
        return {
            "status": "unreachable",
            "status_code": None,
            "final_url": None,
            "identity_verification": None,
            "message": (
                "Website hostname is unavailable or not publicly accessible."
            )
        }

    try:
        # Redirects are deliberately not followed.
        with requests.get(
            normalized,
            headers={"User-Agent": USER_AGENT},
            timeout=TIMEOUT,
            allow_redirects=False,
            stream=True
        ) as response:

            status_code = response.status_code

            result = {
                "status": (
                    "accessible"
                    if 200 <= status_code < 400
                    else "unreachable"
                ),
                "status_code": status_code,
                "final_url": response.url,
                "identity_verification": None,
                "message": (
                    "Website returned an HTTP response. "
                    "Redirects are not followed."
                    if 200 <= status_code < 400
                    else "Website returned an HTTP error."
                )
            }

            should_read_page = (
                bool(job_title or company_name)
                and 200 <= status_code < 300
            )

            if should_read_page:
                content_type = response.headers.get(
                    "Content-Type", ""
                ).lower()

                if "text/html" in content_type:
                    page_content = response.raw.read(
                        MAX_PAGE_BYTES,
                        decode_content=True
                    ).decode("utf-8", errors="ignore")

                    parser = PageMetadataParser()
                    parser.feed(page_content)

                    page_metadata = parser.get_metadata()

                    if company_name:
                        result["identity_verification"] = (
                            check_company_identity(
                                company_name,
                                page_metadata
                            )
                        )

                    if job_title:
                        if job_title.casefold() in page_content.casefold():
                            result["status"] = "job_title_found"
                            result["message"] = (
                                "Job title was found in the supplied careers page."
                            )
                        else:
                            result["status"] = "job_title_not_found"
                            result["message"] = (
                                "Job title was not found in the checked page content."
                            )

                elif company_name:
                    result["identity_verification"] = {
                        "status": "inconclusive",
                        "company_name": company_name,
                        "page_identity": [],
                        "matched_terms": [],
                        "message": (
                            "The supplied website did not return an HTML page "
                            "that could be checked for company identity."
                        )
                    }

            return result

    except requests.RequestException:
        return {
            "status": "unreachable",
            "status_code": None,
            "final_url": None,
            "identity_verification": None,
            "message": "Website could not be accessed."
        }


def verify_company(
    website_url: str = None,
    recruiter_email: str = None,
    careers_url: str = None,
    job_title: str = None,
    company_name: str = None
):
    website_hostname = get_hostname(website_url)

    email_domain = (
        recruiter_email.strip().lower().rsplit("@", 1)[-1]
        if recruiter_email and "@" in recruiter_email
        else None
    )

    domain_hostname = website_hostname or email_domain

    if website_url:
        website_result = check_web_page(
            website_url,
            company_name=company_name
        )
    else:
        website_result = {
            "status": "unknown",
            "status_code": None,
            "final_url": None,
            "identity_verification": {
                "status": "not_checked",
                "company_name": company_name,
                "page_identity": [],
                "matched_terms": [],
                "message": "No company website was provided."
            },
            "message": "Company website was not provided."
        }

    domain_result = check_domain(domain_hostname)

    email_result = check_email(
        recruiter_email,
        website_hostname
    )

    if careers_url:
        careers_result = check_web_page(
            careers_url,
            job_title=job_title
        )
    else:
        careers_result = None

    return {
        "website_verification": website_result,
        "domain_verification": domain_result,
        "email_verification": email_result,
        "careers_verification": careers_result
    }
