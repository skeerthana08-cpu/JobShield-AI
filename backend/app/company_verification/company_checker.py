
from app.company_verification.website_checker import check_company_website
from app.company_verification.domain_checker import check_domain
from app.company_verification.email_checker import check_company_email
from app.company_verification.careers_checker import check_careers_page


def verify_company(
    website_url: str = None,
    recruiter_email: str = None,
    careers_url: str = None,
    job_title: str = None
):

    # Website verification
    website_result = check_company_website(website_url)

    # Domain verification
    domain_result = check_domain(website_url)

    # Email verification
    email_result = None

    if recruiter_email and website_url:
        email_result = check_company_email(
            website_url,
            recruiter_email
        )
    elif recruiter_email:
        email_result = {
            "status": "unable_to_verify",
            "message": "Company website is required to compare email domains"
        }

    # Careers page verification
    careers_result = None

    if careers_url:
        careers_result = check_careers_page(
            careers_url,
            job_title
        )

    return {
        "website_verification": website_result,
        "domain_verification": domain_result,
        "email_verification": email_result,
        "careers_verification": careers_result
    }
