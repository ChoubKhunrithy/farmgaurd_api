import httpx
from fastapi.testclient import TestClient

from src.config.database import db
from src.depends.security import create_access_token, credentials_valid
from src.main import create_app
from tests.test_api_risk import ok_handler


def client():
    return TestClient(create_app(transport=httpx.MockTransport(ok_handler), cache_ttl=60))


def test_credentials_are_checked_in_constant_time_and_case_insensitive_email():
    assert credentials_valid(" Admin@Example.com ", "correct horse battery")
    assert not credentials_valid("admin@example.com", "wrong")
    assert not credentials_valid("other@example.com", "correct horse battery")


def test_login_me_and_bad_credentials():
    with client() as c:
        assert c.post("/api/v1/auth/login", json={"email": "admin@example.com", "password": "nope"}).status_code == 401
        r = c.post("/api/v1/auth/login", json={"email": "admin@example.com", "password": "correct horse battery"})
        assert r.status_code == 200 and r.json()["token_type"] == "bearer"
        h = {"Authorization": "Bearer " + r.json()["access_token"]}
        assert c.get("/api/v1/auth/me", headers=h).json() == {"email": "admin@example.com", "role": "admin"}
        assert c.get("/api/v1/auth/me").status_code == 401


def test_non_admin_role_token_is_forbidden():
    with client() as c:
        token = create_access_token("farmer@example.com", role="farmer")
        assert c.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 403


def test_login_rate_limit():
    with client() as c:
        codes = [c.post("/api/v1/auth/login", json={"email": "admin@example.com", "password": "x"}).status_code for _ in range(11)]
    assert codes[:10] == [401] * 10 and codes[10] == 429


def test_admin_stats_requires_token_and_counts():
    with client() as c:
        assert c.get("/api/v1/admin/stats").status_code == 401
        c.post("/api/v1/reports", json={"province_id": "kratie", "kind": "flood", "severity": 1, "note": "a"})
        db.set_sub_province(5, "kandal")
        r = c.post("/api/v1/auth/login", json={"email": "admin@example.com", "password": "correct horse battery"})
        h = {"Authorization": "Bearer " + r.json()["access_token"]}
        s = c.get("/api/v1/admin/stats", headers=h).json()
    assert s == {"provinces": 6, "reports": {"pending": 1, "verified": 0, "rejected": 0}, "telegram_subscribers": 1}


def test_startup_fails_fast_without_secret_key(monkeypatch):
    import pytest
    from src.config.settings import settings
    monkeypatch.setattr(settings, "SECRET_KEY", "")
    with pytest.raises(RuntimeError):
        with TestClient(create_app(transport=httpx.MockTransport(ok_handler))):
            pass
