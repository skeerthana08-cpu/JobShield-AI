
def verify_company(
    website_url: str = None,
    recruiter_email: str = None,
    careers_url: str = None,
    job_title: str = None
):
    """
    Temporarily disables external company verification
    for the public demo.

    No external HTTP or DNS requests are performed.
    """

    website_result = {
        "status": "temporarily_disabled",
        "message": "External website verification is temporarily disabled for the demo."
    }

    domain_result = {
        "status": "temporarily_disabled",
        "message": "External domain verification is temporarily disabled for the demo."
    }

    email_result = None

    if recruiter_email:
        email_result = {
            "status": "temporarily_disabled",
            "message": "Recruiter email verification is temporarily disabled for the demo."
        }

    careers_result = None

    if careers_url:
        careers_result = {
            "status": "temporarily_disabled",
            "message": "Careers page verification is temporarily disabled for the demo."
        }

    return {
        "website_verification": website_result,
        "domain_verification": domain_result,
        "email_verification": email_result,
        "careers_verification": careers_result
    }
