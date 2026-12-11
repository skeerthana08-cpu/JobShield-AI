
import dns.resolver
import dns.exception
from urllib.parse import urlparse


def check_domain(url: str):

    if not url:
        return {
            "status": "not_provided",
            "message": "Company website was not provided"
        }

    try:
        parsed_url = urlparse(url)

        if (
            parsed_url.scheme not in ["http", "https"]
            or not parsed_url.hostname
        ):
            return {
                "status": "invalid",
                "message": "Invalid company website URL"
            }

        domain = parsed_url.hostname.lower().removeprefix("www.")

        resolver = dns.resolver.Resolver()
        resolver.timeout = 3
        resolver.lifetime = 5

        # Check A records
        try:
            records = resolver.resolve(domain, "A")
            ip_addresses = [
                record.to_text()
                for record in records
            ]
            domain_status = "active"

        except dns.resolver.NXDOMAIN:
            return {
                "status": "inactive",
                "domain": domain,
                "message": "Domain does not exist"
            }

        except dns.resolver.NoAnswer:
            ip_addresses = []
            domain_status = "unknown"

        except dns.exception.Timeout:
            ip_addresses = []
            domain_status = "unknown"

        except Exception:
            ip_addresses = []
            domain_status = "unknown"

        # Check MX records
        try:
            mx_records = resolver.resolve(domain, "MX")

            mail_servers = [
                record.exchange.to_text()
                for record in mx_records
            ]

            email_status = "configured"

        except dns.resolver.NXDOMAIN:
            mail_servers = []
            email_status = "unknown"

        except dns.resolver.NoAnswer:
            mail_servers = []
            email_status = "not_configured"

        except dns.exception.Timeout:
            mail_servers = []
            email_status = "unknown"

        except Exception:
            mail_servers = []
            email_status = "unknown"

        return {
            "status": domain_status,
            "domain": domain,
            "ip_addresses": ip_addresses,
            "email_dns_status": email_status,
            "mail_servers": mail_servers,
            "message": "Domain DNS checks completed"
        }

    except Exception:
        return {
            "status": "unknown",
            "message": "Could not verify domain DNS records"
        }
