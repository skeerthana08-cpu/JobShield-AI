
from app.ml.predictor import predict_job
from app.risk_engine.pattern_detector import detect_suspicious_patterns
from app.company_verification.company_checker import verify_company


def assess_job_risk(
    description: str,
    website_url: str = None,
    recruiter_email: str = None,
    careers_url: str = None,
    job_title: str = None
):
    score = 0
    warnings = []

    # 1. Machine Learning Prediction
    ml_result = predict_job(description)

    if ml_result["prediction"] == "1":
        score += 30
        warnings.append(
            "ML model identified the job as potentially fake"
        )

    # 2. Suspicious Pattern Detection
    pattern_result = detect_suspicious_patterns(description)

    suspicious_patterns = pattern_result["suspicious_patterns"]

    # Assign different weights to different warning categories.
    pattern_weights = {
        "payment_required": 40,
        "guaranteed_job": 15,
        "urgency_pressure": 5,
        "personal_information": 30
    }

    for pattern in suspicious_patterns:
        pattern_score = pattern_weights.get(pattern, 10)
        score += pattern_score

        warnings.append(
            f"Suspicious pattern detected: {pattern}"
        )

    # 3. Company Verification
    company_result = None

    if website_url or recruiter_email or careers_url:

        company_result = verify_company(
            website_url=website_url,
            recruiter_email=recruiter_email,
            careers_url=careers_url,
            job_title=job_title
        )

        # Website verification
        website_result = company_result["website_verification"]

        if website_result["status"] == "unreachable":

            if website_result.get("status_code"):
                score += 5
                warnings.append(
                    "Company website returned an HTTP error"
                )
            else:
                warnings.append(
                    "Company website could not be accessed; verification is inconclusive"
                )

        elif website_result["status"] == "invalid":
            warnings.append(
                "Company website URL is invalid"
            )

        # Domain verification
        domain_result = company_result["domain_verification"]

        if domain_result["status"] == "inactive":
            score += 15
            warnings.append(
                "Company domain does not exist"
            )

        elif domain_result["status"] == "unknown":
            warnings.append(
                "Company domain verification could not be completed"
            )

        # Email verification
        email_result = company_result["email_verification"]

        if email_result:

            if email_result["status"] == "mismatch":
                score += 10
                warnings.append(
                    "Recruiter email domain does not match company website"
                )

            elif email_result["status"] == "invalid":
                warnings.append(
                    "Recruiter email address is invalid"
                )

            elif email_result["status"] in [
                "unknown",
                "unable_to_verify"
            ]:
                warnings.append(
                    "Recruiter email could not be fully verified"
                )

        # Careers page verification
        careers_result = company_result["careers_verification"]

        if careers_result:

            if careers_result["status"] == "unreachable":
                warnings.append(
                    "Company careers page could not be accessed"
                )

            elif careers_result["status"] == "job_title_not_found":
                warnings.append(
                    "Job title was not found on the provided careers page"
                )

            elif careers_result["status"] == "unknown":
                warnings.append(
                    "Careers page verification is inconclusive"
                )

        # Inform the user when external company verification is disabled.
        if website_result["status"] == "temporarily_disabled":
            warnings.append(
                "Company verification is temporarily unavailable; "
                "this does not indicate that the company is fraudulent."
            )

    # 4. Calculate Final Risk Score
    score = min(score, 100)

    if score >= 50:
        risk_level = "High"

    elif score >= 25:
        risk_level = "Medium"

    else:
        risk_level = "Low"

    # 5. Return Analysis Results
    return {
        "risk_score": score,
        "risk_level": risk_level,
        "ml_prediction": ml_result,
        "pattern_analysis": pattern_result,
        "company_verification": company_result,
        "warnings": warnings
    }
