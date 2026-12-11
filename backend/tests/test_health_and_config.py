import pytest
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.main import app


pytestmark = pytest.mark.baseline


def test_home_endpoint(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {
        "message": "AI Fake Job Detection API is running",
        "status": "success",
    }


def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "database": "configured",
    }


def test_unknown_route_returns_404(client):
    response = client.get("/nonexistent-endpoint")
    assert response.status_code == 404


def test_test_env_uses_sqlite_not_mysql():
    assert settings.DATABASE_URL == "sqlite:///:memory:"


@pytest.mark.security_gap
@pytest.mark.xfail(
    strict=True,
    reason="main.py hardcodes localhost CORS origins instead of reading settings.cors_origin_list",
)
def test_cors_middleware_uses_settings_cors_origins():
    cors_middlewares = [
        mw for mw in app.user_middleware if mw.cls is CORSMiddleware
    ]
    assert len(cors_middlewares) == 1
    assert cors_middlewares[0].kwargs.get("allow_origins") == settings.cors_origin_list
