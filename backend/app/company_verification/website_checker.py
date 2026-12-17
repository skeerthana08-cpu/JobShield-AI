
import requests

from app.company_verification.url_security import (
    URLResolutionError,
    UnsafeURLError,
    safe_http_get,
)


def check_company_website(url: str):

    if not url:
        return {
            "status": "not_provided",
            "message": "Company website was not provided"
        }

    try:
        response = safe_http_get(
            url,
            timeout=10,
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
    except UnsafeURLError as error:
        return {
            "status": "invalid",
            "message": str(error)
        }

    except URLResolutionError:
        return {
            "status": "unreachable",
            "message": "Could not resolve the company website hostname"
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
