
import secrets
import smtplib
from email.message import EmailMessage

from app.core.config import settings


def generate_otp() -> str:
    """Generate a secure six-digit OTP."""
    return f"{secrets.randbelow(1_000_000):06d}"


def send_otp_email(recipient_email: str, otp: str) -> None:
    """Send an OTP to the user's email address."""

    if not settings.SMTP_HOST or not settings.SMTP_USERNAME or not settings.SMTP_PASSWORD:
        raise RuntimeError("Email service is not configured.")

    message = EmailMessage()
    message["Subject"] = "JobShield AI - Email Verification"
    message["From"] = settings.SMTP_FROM_EMAIL
    message["To"] = recipient_email

    message.set_content(
        f"""
Hello,

Your JobShield AI verification OTP is: {otp}

This OTP is valid for 5 minutes.
Do not share this code with anyone.

If you did not request this code, please ignore this email.

JobShield AI Team
"""
    )

    with smtplib.SMTP(
        settings.SMTP_HOST,
        settings.SMTP_PORT,
        timeout=15
    ) as server:
        server.starttls()
        server.login(
            settings.SMTP_USERNAME,
            settings.SMTP_PASSWORD
        )
        server.send_message(message)
