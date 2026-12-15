import hashlib
import hmac

from app.core.config import settings


def hash_otp(otp: str, challenge_id: int) -> str:
    message = f"{challenge_id}:{otp}".encode("utf-8")

    return hmac.new(
        settings.JWT_SECRET_KEY.encode("utf-8"),
        message,
        hashlib.sha256
    ).hexdigest()


def verify_otp(
    otp: str,
    challenge_id: int,
    stored_hash: str
) -> bool:
    calculated_hash = hash_otp(otp, challenge_id)

    return hmac.compare_digest(
        calculated_hash,
        stored_hash
    )