"""Day 4 integration tests: end-to-end API flows and database operations."""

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


def test_full_user_flow(client):
    """Document -> ask -> thread -> pin -> export -> evaluate."""
    # 1. List documents (seeded corpus).
    docs = client.get("/api/documents").json()
    assert len(docs) >= 2

    # 2. Open a document and read a section.
    doc_id = docs[0]["id"]
    detail = client.get(f"/api/documents/{doc_id}").json()
    section_id = detail["sections"][0]["id"]
    section = client.get(f"/api/sections/{section_id}").json()
    assert section["body"]

    # 3. Ask a question and get verified citations.
    ans = client.post(
        "/api/ask", json={"question": "What compensation applies for a data breach?"}
    ).json()
    assert ans["refused"] is False
    assert ans["citations"]

    # 4. Create a thread, ask inside it, pin a section.
    thread = client.post("/api/threads", json={"title": "Integration Matter"}).json()
    client.post(
        f"/api/threads/{thread['id']}/ask",
        json={"question": "How is improper disclosure penalised?"},
    )
    client.post(f"/api/threads/{thread['id']}/pin", json={"section_id": section_id})

    # 5. Retrieve the thread with pinned sections.
    tdetail = client.get(f"/api/threads/{thread['id']}").json()
    assert len(tdetail["answers"]) == 1
    assert len(tdetail["pinned_sections"]) == 1

    # 6. Export the research note.
    export = client.get(f"/api/threads/{thread['id']}/export")
    assert export.status_code == 200
    assert "Integration Matter" in export.text

    # 7. Run the evaluation.
    summary = client.post("/api/evaluation/run").json()
    assert summary["total_questions"] == 40
    assert summary["processed"] == 40


def test_database_operations_persist(client, db_session):
    from backend.app.models import Document, Section, Thread

    before_docs = db_session.query(Document).count()
    client.post("/api/threads", json={"title": "Persist Test"})
    assert db_session.query(Thread).count() >= 1
    assert db_session.query(Document).count() == before_docs
    assert db_session.query(Section).count() >= 1


def test_document_upload_ingestion_flow(client):
    content = (
        "SYNTHETIC\n"
        "1. Short title.\nBody one.\n\n"
        "55. Integration section.\nBody two for the upload test.\n"
    ).encode("utf-8")
    resp = client.post(
        "/api/documents/upload",
        files={"file": ("INT_synthetic.txt", content, "text/plain")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["ingestion"]["sections_ingested"] >= 2

    # The uploaded document now appears in the library.
    docs = client.get("/api/documents").json()
    assert any(d["title"] == "Int Synthetic" for d in docs)


def test_thread_pin_unpin_isolation(client):
    t1 = client.post("/api/threads", json={"title": "Thread 1"}).json()
    t2 = client.post("/api/threads", json={"title": "Thread 2"}).json()
    sid = client.get("/api/documents").json()[0]
    sid = client.get(f"/api/documents/{sid['id']}").json()["sections"][0]["id"]

    client.post(f"/api/threads/{t1['id']}/pin", json={"section_id": sid})
    assert len(client.get(f"/api/threads/{t1['id']}/pinned").json()) == 1
    assert client.get(f"/api/threads/{t2['id']}/pinned").json() == []

    # Unpin clears only thread 1.
    client.post(f"/api/threads/{t1['id']}/unpin", json={"section_id": sid})
    assert client.get(f"/api/threads/{t1['id']}/pinned").json() == []


def test_evaluation_metrics_present(client):
    summary = client.post("/api/evaluation/run").json()
    for key in (
        "total_questions", "processed", "failed", "refused", "refusal_rate",
        "valid_citations", "invalid_citations", "missing_expected",
        "citation_accuracy", "expected_section_coverage", "results",
        "metrics_explanation", "is_synthetic_fixture",
    ):
        assert key in summary
    assert summary["is_synthetic_fixture"] is True
    assert "synthetic" in summary["disclaimer"].lower()


def test_health_endpoint_reports_status(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["documents"] >= 2


def test_frontend_backend_communication_via_proxy_contract(client):
    """The frontend expects these response shapes from the backend."""
    health = client.get("/api/health").json()
    assert set(["documents", "sections", "embedding_status"]).issubset(health.keys())

    dashboard = client.get("/api/dashboard").json()
    assert set(
        ["documents", "sections", "threads", "answers", "pinned"]
    ).issubset(dashboard.keys())

    eval_q = client.get("/api/evaluation/questions").json()
    assert len(eval_q) == 40
    assert {"id", "question", "expected_section"}.issubset(eval_q[0].keys())
