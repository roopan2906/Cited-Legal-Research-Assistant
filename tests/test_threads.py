"""Tests for Day 3 research threads: create, list, pin/unpin, isolation."""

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


def _make_thread(client, title="Test Matter"):
    return client.post("/api/threads", json={"title": title}).json()


def _first_section_id(client):
    doc = client.get("/api/documents").json()[0]
    detail = client.get(f"/api/documents/{doc['id']}").json()
    return detail["sections"][0]["id"]


# ---- Thread creation, listing, retrieval ----

def test_create_thread(client):
    t = _make_thread(client, "Compensation Research")
    assert t["id"]
    assert t["title"] == "Compensation Research"
    assert t["answer_count"] == 0
    assert t["pinned_count"] == 0


def test_create_thread_validates_empty_title(client):
    resp = client.post("/api/threads", json={"title": ""})
    assert resp.status_code == 422


def test_list_threads(client):
    _make_thread(client, "Matter A")
    _make_thread(client, "Matter B")
    threads = client.get("/api/threads").json()
    assert len(threads) >= 2
    assert all("pinned_count" in t for t in threads)


def test_get_thread_detail(client):
    t = _make_thread(client)
    resp = client.get(f"/api/threads/{t['id']}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == t["id"]
    assert data["answers"] == []
    assert data["pinned_sections"] == []


def test_get_thread_not_found(client):
    assert client.get("/api/threads/999999").status_code == 404


def test_update_thread_title(client):
    t = _make_thread(client, "Old Title")
    resp = client.patch(f"/api/threads/{t['id']}", json={"title": "New Title"})
    assert resp.status_code == 200
    assert resp.json()["title"] == "New Title"


# ---- Save questions and answers ----

def test_ask_in_thread_saves_answer(client):
    t = _make_thread(client)
    resp = client.post(
        f"/api/threads/{t['id']}/ask",
        json={"question": "What compensation applies for a data breach?"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["thread_id"] == t["id"]
    assert data["refused"] is False

    detail = client.get(f"/api/threads/{t['id']}").json()
    assert len(detail["answers"]) == 1


def test_ask_in_nonexistent_thread(client):
    resp = client.post(
        "/api/threads/999999/ask", json={"question": "What is compensation?"}
    )
    assert resp.status_code == 404


# ---- Pin / unpin ----

def test_pin_and_list_section(client):
    t = _make_thread(client)
    sid = _first_section_id(client)
    resp = client.post(f"/api/threads/{t['id']}/pin", json={"section_id": sid})
    assert resp.status_code == 200
    assert resp.json()["pinned_count"] == 1

    pinned = client.get(f"/api/threads/{t['id']}/pinned").json()
    assert len(pinned) == 1
    assert pinned[0]["section_id"] == sid


def test_unpin_section(client):
    t = _make_thread(client)
    sid = _first_section_id(client)
    client.post(f"/api/threads/{t['id']}/pin", json={"section_id": sid})
    resp = client.post(f"/api/threads/{t['id']}/unpin", json={"section_id": sid})
    assert resp.status_code == 200
    assert resp.json()["pinned_count"] == 0
    assert client.get(f"/api/threads/{t['id']}/pinned").json() == []


def test_pin_nonexistent_section_rejected(client):
    t = _make_thread(client)
    resp = client.post(
        f"/api/threads/{t['id']}/pin", json={"section_id": 999999}
    )
    assert resp.status_code == 404


def test_pin_is_idempotent(client):
    t = _make_thread(client)
    sid = _first_section_id(client)
    client.post(f"/api/threads/{t['id']}/pin", json={"section_id": sid})
    resp = client.post(f"/api/threads/{t['id']}/pin", json={"section_id": sid})
    # Pinning the same section twice should not double-count.
    assert resp.json()["pinned_count"] == 1


# ---- Thread isolation ----

def test_thread_isolation(client):
    t1 = _make_thread(client, "Matter One")
    t2 = _make_thread(client, "Matter Two")
    sid = _first_section_id(client)

    # Pin a section into thread 1 only.
    client.post(f"/api/threads/{t1['id']}/pin", json={"section_id": sid})

    # Thread 2 must not see it.
    assert client.get(f"/api/threads/{t2['id']}/pinned").json() == []
    # Thread 1 sees exactly one pinned section.
    assert len(client.get(f"/api/threads/{t1['id']}/pinned").json()) == 1


def test_pinned_sections_preserve_metadata(client):
    t = _make_thread(client)
    sid = _first_section_id(client)
    client.post(f"/api/threads/{t['id']}/pin", json={"section_id": sid})
    pinned = client.get(f"/api/threads/{t['id']}/pinned").json()
    cite = pinned[0]
    assert cite["citation_label"]
    assert cite["document_title"]
    assert cite["section_number"]
    assert cite["excerpt"]
