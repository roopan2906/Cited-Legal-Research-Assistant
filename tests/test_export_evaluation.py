"""Tests for Day 3 research-note export and the evaluation framework."""

import pytest
from fastapi.testclient import TestClient

from backend.app.database import get_db
from backend.app.main import app
from backend.app.export import export_thread_html
from backend.app.evaluation import load_eval_dataset


@pytest.fixture()
def client(db_session):
    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


# ---- Export: research notes ----

def _make_thread_with_answer(client):
    t = client.post("/api/threads", json={"title": "Export Test"}).json()
    client.post(
        f"/api/threads/{t['id']}/ask",
        json={"question": "What compensation applies for a data breach?"},
    )
    return t


def test_export_thread_returns_html(client):
    t = _make_thread_with_answer(client)
    resp = client.get(f"/api/threads/{t['id']}/export")
    assert resp.status_code == 200
    html = resp.text
    assert "<html" in html.lower()
    assert "Export Test" in html
    assert "Research Questions" in html or "Research Questions &amp; Answers" in html


def test_export_includes_refusal_status(client):
    t = client.post("/api/threads", json={"title": "Refusal Export"}).json()
    client.post(
        f"/api/threads/{t['id']}/ask",
        json={"question": "What is the recipe for chocolate cake?"},
    )
    html = client.get(f"/api/threads/{t['id']}/export").text
    assert "refused" in html.lower()


def test_export_preserves_citations(client):
    t = _make_thread_with_answer(client)
    html = client.get(f"/api/threads/{t['id']}/export").text
    # The verified citation label should appear in the exported note.
    doc = client.get("/api/documents").json()[0]
    detail = client.get(f"/api/documents/{doc['id']}").json()
    label = detail["sections"][0]["citation_label"]
    # Extract the substring up to the en-dash to match a label fragment.
    assert label.split("–")[0] in html


def test_export_includes_pinned_sections(client):
    t = _make_thread_with_answer(client)
    doc = client.get("/api/documents").json()[0]
    sid = client.get(f"/api/documents/{doc['id']}").json()["sections"][0]["id"]
    client.post(f"/api/threads/{t['id']}/pin", json={"section_id": sid})
    html = client.get(f"/api/threads/{t['id']}/export").text
    assert "Pinned Legal Sections" in html


def test_export_not_found(client):
    assert client.get("/api/threads/999999/export").status_code == 404


def test_export_empty_thread(client):
    t = client.post("/api/threads", json={"title": "Empty Thread"}).json()
    html = client.get(f"/api/threads/{t['id']}/export").text
    assert "Empty Thread" in html


# ---- Evaluation: dataset + run ----

def test_eval_dataset_has_40_questions():
    dataset = load_eval_dataset()
    assert len(dataset) == 40
    for q in dataset:
        assert "id" in q
        assert "question" in q
        assert "expected_section" in q
        assert "expected_document" in q
    ids = [q["id"] for q in dataset]
    assert ids == sorted(ids)
    assert ids[0] == 1
    assert ids[-1] == 40


def test_evaluation_endpoints(client):
    questions = client.get("/api/evaluation/questions").json()
    assert len(questions) == 40
    assert questions[0]["id"] == 1

    resp = client.post("/api/evaluation/run")
    assert resp.status_code == 200
    summary = resp.json()
    assert summary["total_questions"] == 40
    assert summary["processed"] == 40
    assert "citation_accuracy" in summary
    assert "expected_section_coverage" in summary
    assert len(summary["results"]) == 40


def test_citation_accuracy_calculation_is_defined(client):
    summary = client.post("/api/evaluation/run").json()
    # Accuracy = valid / total_cited * 100; with verified-only citations the
    # invalid count must be zero and accuracy must be between 0 and 100.
    total_cited = summary["valid_citations"] + summary["invalid_citations"]
    assert total_cited > 0
    assert summary["invalid_citations"] == 0
    expected = (summary["valid_citations"] / total_cited * 100)
    assert abs(summary["citation_accuracy"] - round(expected, 2)) < 0.01


def test_expected_section_coverage_separate_from_accuracy(client):
    summary = client.post("/api/evaluation/run").json()
    # Coverage is a separate metric over expected sections.
    total = summary["total_questions"]
    found = total - summary["missing_expected"]
    assert abs(summary["expected_section_coverage"] - round(found / total * 100, 2)) < 0.01


def test_evaluation_individual_results(client):
    summary = client.post("/api/evaluation/run").json()
    for r in summary["results"]:
        assert "expected_found" in r
        assert "cited_sections" in r
        assert "valid_citations" in r
        assert "correct" in r
