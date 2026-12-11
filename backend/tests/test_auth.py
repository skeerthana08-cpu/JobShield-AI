from datetime import timedelta

import pytest
from jose import jwt

from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User, UserRole


pytestmark = pytest.mark.baseline


# ---------------------------------------------------------------------------
# 1. Student registration & duplicate email handling
# ---------------------------------------------------------------------------

def test_register_student_success(client, db_session):
    payload = {
        "full_name": "Alice Student",
        "email": "alice@example.com",
        "password": "StrongPassword123!",
    }
    response = client.post("/auth/register", json=payload)

    assert response.status_code == 201
    data = response.json()
    assert data["full_name"] == "Alice Student"
    assert data["email"] == "alice@example.com"
    assert data["role"] == "student"
    assert data["is_active"] is True
    assert "hashed_password" not in data

    saved = db_session.query(User).filter(User.email == "alice@example.com").first()
    assert saved is not None
    assert saved.hashed_password != payload["password"]
    assert verify_password(payload["password"], saved.hashed_password)


def test_register_duplicate_email_rejected(client, student_user):
    response = client.post(
        "/auth/register",
        json={
            "full_name": "Duplicate User",
            "email": student_user.email,
            "password": "StrongPassword123!",
        },
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Email already registered"


@pytest.mark.parametrize(
    "payload",
    [
        {"full_name": "A", "email": "valid@example.com", "password": "Password123"},
        {"full_name": "Valid Name", "email": "not-an-email", "password": "Password123"},
        {"full_name": "Valid Name", "email": "valid@example.com", "password": "short"},
    ],
)
def test_register_invalid_inputs_return_422(client, payload):
    response = client.post("/auth/register", json=payload)
    assert response.status_code == 422


# ---------------------------------------------------------------------------
# 2. Student login & password verification
# ---------------------------------------------------------------------------

def test_student_login_success_and_profile(client, student_user):
    response = client.post(
        "/auth/login",
        json={"email": student_user.email, "password": "StudentPass123!"},
    )
    assert response.status_code == 200
    token_data = response.json()
    assert token_data["token_type"] == "bearer"

    decoded = jwt.decode(
        token_data["access_token"],
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
    )
    assert decoded["sub"] == str(student_user.id)

    me_response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token_data['access_token']}"},
    )
    assert me_response.status_code == 200
    assert me_response.json()["email"] == student_user.email


def test_login_wrong_password_rejected(client, student_user):
    response = client.post(
        "/auth/login",
        json={"email": student_user.email, "password": "WrongPassword!"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"


def test_login_unknown_email_rejected(client):
    response = client.post(
        "/auth/login",
        json={"email": "missing@example.com", "password": "Password123!"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"


# ---------------------------------------------------------------------------
# 3. Admin login & role permissions
# ---------------------------------------------------------------------------

def test_admin_login_and_role_checks(client, admin_user):
    login_resp = client.post(
        "/auth/login",
        json={"email": admin_user.email, "password": "AdminPass123!"},
    )
    assert login_resp.status_code == 200
    headers = {"Authorization": f"Bearer {login_resp.json()['access_token']}"}

    admin_check = client.get("/auth/admin-check", headers=headers)
    assert admin_check.status_code == 200
    assert admin_check.json()["message"] == "Admin access granted"

    student_check = client.get("/auth/student-check", headers=headers)
    assert student_check.status_code == 403
    assert student_check.json()["detail"] == "Student access required"


def test_student_role_checks_and_admin_forbidden(client, student_headers):
    student_check = client.get("/auth/student-check", headers=student_headers)
    assert student_check.status_code == 200

    admin_check = client.get("/auth/admin-check", headers=student_headers)
    assert admin_check.status_code == 403
    assert admin_check.json()["detail"] == "Admin access required"


# ---------------------------------------------------------------------------
# 4. Unauthorized access & account deactivation
# ---------------------------------------------------------------------------

def test_missing_bearer_token_rejected(client):
    response = client.get("/auth/me")
    assert response.status_code == 403


@pytest.mark.parametrize(
    "token",
    [
        "not-a-valid-jwt",
        create_access_token(subject="not-an-int"),
        create_access_token(subject="999999"),
        create_access_token(subject="1", expires_delta=timedelta(minutes=-5)),
    ],
)
def test_invalid_or_expired_jwt_rejected(client, token):
    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 401


def test_inactive_user_cannot_login(client, db_session):
    inactive_user = User(
        full_name="Inactive Student",
        email="inactive@example.com",
        hashed_password=hash_password("InactivePass123!"),
        role=UserRole.STUDENT,
        is_active=False,
    )
    db_session.add(inactive_user)
    db_session.commit()

    response = client.post(
        "/auth/login",
        json={"email": "inactive@example.com", "password": "InactivePass123!"},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Account is inactive"


@pytest.mark.security_gap
@pytest.mark.xfail(
    strict=True,
    reason="get_current_user() does not check user.is_active for already-issued JWTs",
)
def test_deactivated_user_existing_jwt_rejected(client, db_session, student_user, student_headers):
    student_user.is_active = False
    db_session.commit()

    response = client.get("/auth/me", headers=student_headers)
    assert response.status_code in (401, 403)
