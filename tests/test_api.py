"""API integration tests for the Day 2 endpoints (no live Gemini, no internet)."""

import pytest
from fastapi.testclient import TestClient

from backend.app.database import get_db
from backend.app.main import app


@pytest.fixture()
def client(db_session):
    """TestClient with the test database injected into get_db."""

    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def test_health_endpoint(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["documents"] >= 2
    assert "embedding_status" in data
    assert "semantic_enabled" in data


def test_documents_endpoint(client):
    resp = client.get("/api/documents")
    assert resp.status_code == 200
    docs = resp.json()
    assert len(docs) >= 2
    titles = [d["title"] for d in docs]
    assert "Synthetic Example Act, 2000" in titles
    assert "Synthetic Example Rules, 2021" in titles
    assert all(d["section_count"] >= 1 for d in docs)


def test_ask_returns_full_payload(client):
    resp = client.post("/api/ask", json={"question": "What compensation applies for a data breach?"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["refused"] is False
    assert data["answer"]
    assert data["citations"]
    assert "retrieval_mode" in data
    assert "embedding_status" in data
    assert data["mode"] in ("gemini", "local-extractive")
    assert isinstance(data["closest_sections"], list)


def test_ask_refusal_payload(client):
    resp = client.post("/api/ask", json={"question": "What is the recipe for chocolate cake?"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["refused"] is True
    assert data["citations"] == []
    assert data["mode"] == "refusal"
    assert isinstance(data["closest_sections"], list)


def test_ask_validates_short_question(client):
    resp = client.post("/api/ask", json={"question": "ab"})
    assert resp.status_code == 422  # pydantic min_length validation


def test_thread_endpoint(client):
    # Create a thread via an ask.
    ask_resp = client.post(
        "/api/ask", json={"question": "How is data breach compensation determined?"}
    )
    thread_id = ask_resp.json()["thread_id"]
    resp = client.get(f"/api/threads/{thread_id}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == thread_id
    assert data["answers"]
    assert data["answers"][0]["question"]


def test_thread_not_found(client):
    resp = client.get("/api/threads/999999")
    assert resp.status_code == 404
