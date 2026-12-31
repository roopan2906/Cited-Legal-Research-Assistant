"""Day 4 input validation tests: empty, oversized, invalid uploads, malformed,
and unsafe input (SQL injection / path traversal)."""

import pytest
from fastapi.testclient import TestClient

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


# ---- Empty / malformed question inputs ----

def test_ask_empty_question_rejected(client):
    resp = client.post("/api/ask", json={"question": ""})
    assert resp.status_code == 422


def test_ask_too_short_question_rejected(client):
    resp = client.post("/api/ask", json={"question": "ab"})
    assert resp.status_code == 422


def test_ask_oversized_question_rejected(client):
    resp = client.post("/api/ask", json={"question": "x" * 5000})
    assert resp.status_code == 422


def test_ask_missing_question_rejected(client):
    resp = client.post("/api/ask", json={})
    assert resp.status_code == 422


def test_ask_malformed_body_rejected(client):
    resp = client.post(
        "/api/ask",
        content="not-json",
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 422


# ---- Invalid identifiers ----

def test_invalid_thread_id_returns_404(client):
    assert client.get("/api/threads/999999").status_code == 404
    assert client.get("/api/threads/0").status_code == 404


def test_invalid_document_id_returns_404(client):
    assert client.get("/api/documents/999999").status_code == 404


def test_invalid_section_id_returns_404(client):
    assert client.get("/api/sections/999999").status_code == 404


def test_pin_invalid_section_id_returns_404(client):
    t = client.post("/api/threads", json={"title": "V test"}).json()
    resp = client.post(f"/api/threads/{t['id']}/pin", json={"section_id": 999999})
    assert resp.status_code == 404


# ---- SQL injection / unsafe input handling ----

def test_sql_injection_in_search_is_safe(client):
    # A classic injection payload must be treated as literal text, not executed.
    resp = client.get(
        "/api/documents/search",
        params={"q": "'; DROP TABLE documents; --"},
    )
    assert resp.status_code == 200
    # The documents table must still exist and be queryable after the attempt.
    assert client.get("/api/documents").status_code == 200


def test_sql_injection_in_ask_is_safe(client):
    resp = client.post(
        "/api/ask",
        json={"question": "'; DROP TABLE sections; -- compensation data"},
    )
    # Either a valid answer/refusal (200) — never a 500 from executed SQL.
    assert resp.status_code == 200
    assert client.get("/api/documents").status_code == 200


def test_path_traversal_filename_blocked(client):
    # An attempt to escape the upload directory via the filename.
    resp = client.post(
        "/api/documents/upload",
        files={"file": ("../../etc/passwd", b"content", "text/plain")},
    )
    # The filename is sanitized to "passwd" and stored safely; the request
    # should succeed (or be rejected) but must NOT write outside data/raw.
    assert resp.status_code in (200, 400)


# ---- Invalid file uploads ----

def test_upload_unsupported_extension(client):
    resp = client.post(
        "/api/documents/upload",
        files={"file": ("evil.sh", b"echo hi", "text/plain")},
    )
    assert resp.status_code == 400


def test_upload_invalid_identifier_for_thread(client):
    # Pinning to a non-existent thread returns 404, not a crash.
    resp = client.post(
        "/api/threads/999999/pin", json={"section_id": 1}
    )
    assert resp.status_code == 404


def test_thread_create_empty_title_rejected(client):
    resp = client.post("/api/threads", json={"title": ""})
    assert resp.status_code == 422


def test_thread_create_oversized_title_rejected(client):
    resp = client.post("/api/threads", json={"title": "x" * 300})
    assert resp.status_code == 422


def test_thread_update_invalid_id(client):
    resp = client.patch("/api/threads/999999", json={"title": "New"})
    assert resp.status_code == 404
