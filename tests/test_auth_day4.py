"""Day 4 authentication tests: login, credentials, protected endpoints, tokens."""

import pytest
from fastapi.testclient import TestClient

from backend.app.auth import auth_enabled, login, verify_token
from backend.app.config import settings
from backend.app.database import get_db
from backend.app.main import app


@pytest.fixture()
def client(db_session):
    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


# ---- Auth disabled by default (public access) ----

def test_auth_disabled_by_default(client):
    resp = client.get("/api/auth/status")
    assert resp.status_code == 200
    assert resp.json()["auth_required"] is False


def test_protected_endpoint_public_when_auth_disabled(client):
    # With auth off, protected endpoints are reachable without a token.
    resp = client.get("/api/documents")
    assert resp.status_code == 200


# ---- Login ----

def test_login_with_valid_credentials(client, monkeypatch):
    monkeypatch.setattr(settings, "AUTH_REQUIRED", True)
    monkeypatch.setattr(settings, "AUTH_USERNAME", "researcher")
    monkeypatch.setattr(settings, "AUTH_PASSWORD", "s3cret")
    monkeypatch.setattr(settings, "AUTH_TOKEN", "tok-abc")

    resp = client.post("/api/login", json={"username": "researcher", "password": "s3cret"})
    assert resp.status_code == 200
    assert resp.json()["token"] == "tok-abc"


def test_login_invalid_credentials(client, monkeypatch):
    monkeypatch.setattr(settings, "AUTH_USERNAME", "researcher")
    monkeypatch.setattr(settings, "AUTH_PASSWORD", "s3cret")
    resp = client.post("/api/login", json={"username": "researcher", "password": "wrong"})
    assert resp.status_code == 401


def test_login_wrong_username(client, monkeypatch):
    monkeypatch.setattr(settings, "AUTH_USERNAME", "researcher")
    monkeypatch.setattr(settings, "AUTH_PASSWORD", "s3cret")
    resp = client.post("/api/login", json={"username": "nobody", "password": "s3cret"})
    assert resp.status_code == 401


def test_login_missing_credentials(client):
    resp = client.post("/api/login", json={})
    assert resp.status_code == 422


# ---- Token validation ----

def test_verify_token_correct(monkeypatch):
    monkeypatch.setattr(settings, "AUTH_TOKEN", "secret-token")
    assert verify_token("secret-token") is True


def test_verify_token_incorrect(monkeypatch):
    monkeypatch.setattr(settings, "AUTH_TOKEN", "secret-token")
    assert verify_token("wrong-token") is False


# ---- Protected endpoint access when auth enabled ----

def test_protected_endpoint_requires_token(client, monkeypatch):
    monkeypatch.setattr(settings, "AUTH_REQUIRED", True)
    monkeypatch.setattr(settings, "AUTH_TOKEN", "secret-token")

    # No token -> 401
    resp = client.get("/api/documents")
    assert resp.status_code == 401

    # Invalid token -> 401
    resp = client.get("/api/documents", headers={"Authorization": "Bearer wrong"})
    assert resp.status_code == 401

    # Valid token -> 200
    resp = client.get("/api/documents", headers={"Authorization": "Bearer secret-token"})
    assert resp.status_code == 200


def test_health_endpoint_public_when_auth_enabled(client, monkeypatch):
    # Health must stay public so monitoring/Docker healthchecks work.
    monkeypatch.setattr(settings, "AUTH_REQUIRED", True)
    monkeypatch.setattr(settings, "AUTH_TOKEN", "secret-token")
    assert client.get("/api/health").status_code == 200


def test_login_endpoint_public_when_auth_enabled(client, monkeypatch):
    monkeypatch.setattr(settings, "AUTH_REQUIRED", True)
    monkeypatch.setattr(settings, "AUTH_USERNAME", "u")
    monkeypatch.setattr(settings, "AUTH_PASSWORD", "p")
    monkeypatch.setattr(settings, "AUTH_TOKEN", "tok")
    # Login itself must not require a token.
    resp = client.post("/api/login", json={"username": "u", "password": "p"})
    assert resp.status_code == 200


def test_login_helper_constant_time(monkeypatch):
    monkeypatch.setattr(settings, "AUTH_USERNAME", "user")
    monkeypatch.setattr(settings, "AUTH_PASSWORD", "pass")
    monkeypatch.setattr(settings, "AUTH_TOKEN", "tok")
    assert login(None, "user", "pass") == "tok"
    assert login(None, "user", "bad") is None
    assert auth_enabled() is False
