       
import re
import requests
from bs4 import BeautifulSoup

from app.company_verification.url_security import (
    URLResolutionError,
    UnsafeURLError,
    safe_http_get,
)


def normalize_text(text: str):
    """Normalize text for reliable job-title matching."""
    return re.sub(
        r"[^a-z0-9]+",
        " ",
        text.lower()
    ).strip()


def check_careers_page(careers_url: str, job_title: str):

    if not careers_url or not job_title:
        return {
            "status": "not_provided",
            "message": "Careers URL or job title is missing"
        }

    try:
        response = safe_http_get(
            careers_url,
            timeout=10,
            headers={
                "User-Agent": "Mozilla/5.0"
            }
        )

        # Handle HTTP errors and blocked access
        if response.status_code >= 400:
            return {
                "status": "unable_to_check",
                "status_code": response.status_code,
                "message": (
                    "Careers page blocked automated access"
                    if response.status_code in [401, 403]
                    else "Careers page returned an HTTP error"
                )
            }

        # Check whether the response contains HTML
        content_type = response.headers.get(
            "Content-Type", ""
        ).lower()

        if "html" not in content_type:
            return {
                "status": "unable_to_check",
                "message": "Careers page did not return HTML content"
            }

        # Extract readable page text
        soup = BeautifulSoup(
            response.text,
            "html.parser"
        )

        # Remove scripts and styles
        for element in soup(["script", "style", "noscript"]):
            element.decompose()

        page_text = soup.get_text(" ", strip=True)

        normalized_page = normalize_text(page_text)
        normalized_title = normalize_text(job_title)

        # Check whether the job title exists
        title_found = (
            normalized_title in normalized_page
        )

        if title_found:
            status = "job_title_found"
            message = "Job title found on the careers page"
        else:
            status = "job_title_not_found"
            message = (
                "Job title was not found on the careers page. "
                "This does not prove that the job is fake."
            )

        return {
            "status": status,
            "careers_url": response.url,
            "job_title": job_title,
            "message": message
        }

    except UnsafeURLError as error:
        return {
            "status": "invalid",
            "message": str(error)
        }

    except URLResolutionError:
        return {
            "status": "unable_to_check",
            "message": "Could not resolve the careers page hostname"
        }

    except requests.Timeout:
        return {
            "status": "unable_to_check",
            "message": "Careers page request timed out"
        }

    except requests.RequestException:
        return {
            "status": "unable_to_check",
            "message": "Could not access the careers page"
        }

    except Exception:
        return {
            "status": "unable_to_check",
            "message": "Unexpected error while checking careers page"
        }

