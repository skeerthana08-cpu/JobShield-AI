
import re
import dns.resolver
import dns.exception
from urllib.parse import urlparse


def check_company_email(website_url: str, email: str):

    if not website_url or not email:
        return {
            "status": "invalid",
            "message": "Website or email is missing"
        }

    email = email.strip().lower()

    # Validate email format
    if not re.fullmatch(
        r"[^@\s]+@[^@\s]+\.[^@\s]+",
        email
    ):
        return {
            "status": "invalid",
            "message": "Invalid email format"
        }

    try:
        parsed_url = urlparse(website_url)

        if (
            parsed_url.scheme not in ["http", "https"]
            or not parsed_url.hostname
        ):
            return {
                "status": "invalid",
                "message": "Invalid company website"
            }

        website_domain = (
            parsed_url.hostname.lower().removeprefix("www.")
        )

        email_domain = email.split("@")[-1]

        # Compare website and email domains
        domain_match = email_domain == website_domain

        resolver = dns.resolver.Resolver()
        resolver.timeout = 3
        resolver.lifetime = 5

        # Check email domain MX records
        try:
            mx_records = resolver.resolve(
                email_domain,
                "MX"
            )

            mail_servers = [
                record.exchange.to_text()
                for record in mx_records
            ]

            mx_status = "configured"

        except dns.resolver.NXDOMAIN:
            mail_servers = []
            mx_status = "inactive"

        except dns.resolver.NoAnswer:
            mail_servers = []
            mx_status = "not_configured"

        except dns.exception.Timeout:
            mail_servers = []
            mx_status = "unknown"

        except Exception:
            mail_servers = []
            mx_status = "unknown"

        return {
            "status": (
                "match" if domain_match else "mismatch"
            ),
            "domain_match": domain_match,
            "website_domain": website_domain,
            "email_domain": email_domain,
            "mx_status": mx_status,
            "mail_servers": mail_servers,
            "message": (
                "Email domain matches company website"
                if domain_match
                else "Email domain does not match company website"
            )
        }

    except Exception:
        return {
            "status": "unknown",
            "message": "Could not verify email domain"
        }
