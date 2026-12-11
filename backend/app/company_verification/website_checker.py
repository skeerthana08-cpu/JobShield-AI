
import requests
from urllib.parse import urlparse


def check_company_website(url: str):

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
                "message": "Invalid website URL"
            }

        response = requests.get(
            url,
            timeout=10,
            allow_redirects=True,
            headers={
                "User-Agent": "Mozilla/5.0"
            }
        )

        if response.status_code < 400:
            status = "accessible"
            message = "Company website is accessible"

        elif response.status_code in [401, 403]:
            status = "blocked"
            message = "Company website blocked automated access"

        else:
            status = "unreachable"
            message = "Company website returned an HTTP error"

        return {
            "status": status,
            "status_code": response.status_code,
            "final_url": response.url,
            "message": message
        }
    except requests.Timeout:
        return {
            "status": "unknown",
            "message": "Company website request timed out"
        }

    except requests.RequestException:
        return {
            "status": "unreachable",
            "message": "Could not access the company website"
        }

    except Exception:
        return {
            "status": "unknown",
            "message": "Unexpected error while checking website"
        }
