"""Tests for the Q&A pipeline: evidence-based refusal + verified citations."""

import json

from backend.app.qa import answer_question


def test_supported_question_returns_answer_and_citations(db_session):
    ans = answer_question(db_session, "What compensation applies for a data breach?")
    assert ans.refused is False
    assert ans.answer_text
    citations = json.loads(ans.citations_json or "[]")
    assert len(citations) >= 1
    # Every returned citation must be a real, verified section.
    for c in citations:
        assert c["section_id"]
        assert c["citation_label"]
        assert c["document_title"]


def test_refusal_when_no_supporting_evidence(db_session):
    ans = answer_question(db_session, "What is the capital of France's population in 2099?")
    assert ans.refused is True
    assert "sufficient supporting information" in ans.answer_text
    assert json.loads(ans.citations_json or "[]") == []
    # Retrieval info should be present for transparency.
    assert hasattr(ans, "_retrieval_mode")
    assert ans._embedding_status in ("minilm", "lexical-fallback", "unavailable")


def test_refusal_returns_closest_sections(db_session):
    ans = answer_question(db_session, "What is the recipe for chocolate chip cookies?")
    assert ans.refused is True
    # Closest sections may be empty (no matches) but the attribute exists.
    assert hasattr(ans, "_closest")
    assert isinstance(ans._closest, list)
    for c in ans._closest:
        assert "section_id" in c
        assert "score" in c
        assert "method" in c


def test_answer_creates_thread(db_session):
    ans = answer_question(db_session, "How is data breach compensation determined?")
    assert ans.thread_id is not None
    # A second question in the same thread should reference the same thread.
    ans2 = answer_question(db_session, "What about disclosure penalties?", thread_id=ans.thread_id)
    assert ans2.thread_id == ans.thread_id


def test_refused_answer_is_distinguishable_from_verified(db_session):
    refusal = answer_question(db_session, "quantum entanglement in legal treaties")
    verified = answer_question(db_session, "compensation for failure to protect data")
    assert refusal.refused is True
    assert verified.refused is False
    assert refusal.answer_text != verified.answer_text
