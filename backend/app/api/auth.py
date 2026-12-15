import logging
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.connection import get_db
from app.models.user import User, UserRole
from app.models.otp_challenge import OTPChallenge
from app.schemas.auth import (
    UserRegister,
    UserLogin,
    UserResponse,
    TokenResponse,
    OTPVerify,
    OTPResend,
)
from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
)
from app.services.email_service import generate_otp, send_otp_email
from app.services.otp_service import hash_otp, verify_otp

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["Authentication"])

bearer_scheme = HTTPBearer()

OTP_VALIDITY_MINUTES = 5
OTP_MAX_ATTEMPTS = 5
OTP_RESEND_COOLDOWN_SECONDS = 60


def utc_now():
    return datetime.now(timezone.utc)


def make_utc(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def issue_otp(user: User, purpose: str, db: Session):
    now = utc_now()

    latest = (
        db.query(OTPChallenge)
        .filter(
            OTPChallenge.user_id == user.id,
            OTPChallenge.purpose == purpose,
        )
        .order_by(OTPChallenge.id.desc())
        .first()
    )

    if latest and latest.created_at:
        elapsed = (now - make_utc(latest.created_at)).total_seconds()

        if elapsed < OTP_RESEND_COOLDOWN_SECONDS:
            raise HTTPException(
                status_code=429,
                detail="Please wait before requesting another OTP.",
            )

    # Invalidate previous unused OTP challenges.
    (
        db.query(OTPChallenge)
        .filter(
            OTPChallenge.user_id == user.id,
            OTPChallenge.purpose == purpose,
            OTPChallenge.used_at.is_(None),
        )
        .update(
            {"used_at": now},
            synchronize_session=False,
        )
    )

    otp = generate_otp()

    challenge = OTPChallenge(
        user_id=user.id,
        otp_hash="pending",
        purpose=purpose,
        expires_at=now + timedelta(minutes=OTP_VALIDITY_MINUTES),
        attempts=0,
        max_attempts=OTP_MAX_ATTEMPTS,
        created_at=now,
    )

    try:
        db.add(challenge)
        db.flush()

        challenge.otp_hash = hash_otp(otp, challenge.id)

        send_otp_email(user.email, otp)

        db.commit()
        db.refresh(challenge)

        return challenge

    except Exception:
        logger.exception("OTP issuance failed")
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="Unable to send verification email. Please try again later.",
        )


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
):
    credentials_exception = HTTPException(
        status_code=401,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )

        user_id = payload.get("sub")

        if user_id is None:
            raise credentials_exception

        user_id = int(user_id)

    except (JWTError, ValueError):
        raise credentials_exception

    user = db.query(User).filter(User.id == user_id).first()

    if user is None or not user.is_active or not user.is_verified:
        raise credentials_exception

    return user


def get_admin_user(
    current_user: User = Depends(get_current_user),
):
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )

    return current_user


def get_student_user(
    current_user: User = Depends(get_current_user),
):
    if current_user.role != UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Student access required",
        )

    return current_user


# STUDENT REGISTRATION
@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_user(
    user_data: UserRegister,
    db: Session = Depends(get_db),
):
    existing_user = (
        db.query(User)
        .filter(User.email == user_data.email)
        .first()
    )

    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="Email already registered",
        )

    new_user = User(
        full_name=user_data.full_name,
        email=user_data.email,
        hashed_password=hash_password(user_data.password),
        role=UserRole.STUDENT,
        is_active=True,
        is_verified=False,
    )

    try:
        db.add(new_user)
        db.flush()

        challenge = issue_otp(
            user=new_user,
            purpose="registration",
            db=db,
        )

    except HTTPException:
        db.rollback()
        raise

    return {
        "message": "Registration OTP sent to your email.",
        "challenge_id": challenge.id,
        "purpose": "registration",
    }


# VERIFY STUDENT REGISTRATION OTP
@router.post("/verify-registration", response_model=UserResponse)
def verify_registration(
    otp_data: OTPVerify,
    db: Session = Depends(get_db),
):
    challenge = (
        db.query(OTPChallenge)
        .filter(
            OTPChallenge.id == otp_data.challenge_id,
            OTPChallenge.purpose == "registration",
        )
        .first()
    )

    if not challenge or challenge.used_at is not None:
        raise HTTPException(
            status_code=400,
            detail="Invalid or already used OTP challenge.",
        )

    user = db.query(User).filter(User.id == challenge.user_id).first()

    if not user or not user.is_active:
        raise HTTPException(status_code=400, detail="Invalid account.")

    now = utc_now()

    if make_utc(challenge.expires_at) <= now:
        challenge.used_at = now
        db.commit()
        raise HTTPException(status_code=400, detail="OTP has expired.")

    if challenge.attempts >= challenge.max_attempts:
        challenge.used_at = now
        db.commit()
        raise HTTPException(
            status_code=400,
            detail="Maximum OTP attempts exceeded. Request a new OTP.",
        )

    challenge.attempts += 1

    if not verify_otp(
        otp_data.otp,
        challenge.id,
        challenge.otp_hash,
    ):
        if challenge.attempts >= challenge.max_attempts:
            challenge.used_at = now

        db.commit()
        raise HTTPException(status_code=400, detail="Incorrect OTP.")

    challenge.used_at = now
    user.is_verified = True

    db.commit()
    db.refresh(user)

    return user


# STUDENT AND ADMIN LOGIN
@router.post("/login")
def login_user(
    user_data: UserLogin,
    db: Session = Depends(get_db),
):
    user = (
        db.query(User)
        .filter(User.email == user_data.email)
        .first()
    )

    if not user or not verify_password(
        user_data.password,
        user.hashed_password,
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Account is inactive.",
        )

    if not user.is_verified:
        raise HTTPException(
            status_code=403,
            detail="Please complete email verification before logging in.",
        )

    challenge = issue_otp(
        user=user,
        purpose="login",
        db=db,
    )

    return {
        "message": "Login OTP sent to your email.",
        "challenge_id": challenge.id,
        "purpose": "login",
    }


# VERIFY LOGIN OTP AND ISSUE JWT
@router.post("/verify-login", response_model=TokenResponse)
def verify_login(
    otp_data: OTPVerify,
    db: Session = Depends(get_db),
):
    challenge = (
        db.query(OTPChallenge)
        .filter(
            OTPChallenge.id == otp_data.challenge_id,
            OTPChallenge.purpose == "login",
        )
        .first()
    )

    if not challenge or challenge.used_at is not None:
        raise HTTPException(
            status_code=400,
            detail="Invalid or already used OTP challenge.",
        )

    user = db.query(User).filter(User.id == challenge.user_id).first()

    if not user or not user.is_active or not user.is_verified:
        raise HTTPException(
            status_code=403,
            detail="Account is unavailable.",
        )

    now = utc_now()

    if make_utc(challenge.expires_at) <= now:
        challenge.used_at = now
        db.commit()
        raise HTTPException(status_code=400, detail="OTP has expired.")

    if challenge.attempts >= challenge.max_attempts:
        challenge.used_at = now
        db.commit()
        raise HTTPException(
            status_code=400,
            detail="Maximum OTP attempts exceeded. Request a new OTP.",
        )

    challenge.attempts += 1

    if not verify_otp(
        otp_data.otp,
        challenge.id,
        challenge.otp_hash,
    ):
        if challenge.attempts >= challenge.max_attempts:
            challenge.used_at = now

        db.commit()
        raise HTTPException(status_code=400, detail="Incorrect OTP.")

    challenge.used_at = now
    db.commit()

    token = create_access_token(subject=str(user.id))

    return {
        "access_token": token,
        "token_type": "bearer",
    }


# RESEND OTP
@router.post("/resend-otp")
def resend_otp(
    otp_data: OTPResend,
    db: Session = Depends(get_db),
):
    old_challenge = (
        db.query(OTPChallenge)
        .filter(OTPChallenge.id == otp_data.challenge_id)
        .first()
    )

    if not old_challenge:
        raise HTTPException(
            status_code=404,
            detail="OTP challenge not found.",
        )

    user = db.query(User).filter(User.id == old_challenge.user_id).first()

    if not user or not user.is_active:
        raise HTTPException(
            status_code=400,
            detail="Account is unavailable.",
        )

    if old_challenge.purpose == "registration":
        if user.is_verified:
            raise HTTPException(
                status_code=400,
                detail="This account is already verified.",
            )

    elif old_challenge.purpose == "login":
        if not user.is_verified:
            raise HTTPException(
                status_code=403,
                detail="Please verify your account first.",
            )

    else:
        raise HTTPException(
            status_code=400,
            detail="Invalid OTP purpose.",
        )

    challenge = issue_otp(
        user=user,
        purpose=old_challenge.purpose,
        db=db,
    )

    return {
        "message": "A new OTP has been sent.",
        "challenge_id": challenge.id,
        "purpose": challenge.purpose,
    }


# EXISTING PROTECTED ROUTES
@router.get("/me", response_model=UserResponse)
def get_my_profile(
    current_user: User = Depends(get_current_user),
):
    return current_user


@router.get("/admin-check")
def admin_check(
    current_user: User = Depends(get_admin_user),
):
    return {
        "message": "Admin access granted",
        "user": current_user.full_name,
    }


@router.get("/student-check")
def student_check(
    current_user: User = Depends(get_student_user),
):
    return {
        "message": "Student access granted",
        "user": current_user.full_name,
    }
