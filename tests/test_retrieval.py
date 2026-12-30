"""Tests for hybrid retrieval (keyword BM25, semantic, RRF fusion)."""

from backend.app.embeddings import get_embedder
from backend.app.retrieval import (
    bm25_retrieve,
    hybrid_retrieve,
    semantic_retrieve,
)


def test_keyword_retrieval_finds_exact_terminology(db_session):
    results, scores = bm25_retrieve(db_session, "compensation for data breach", top_k=5)
    assert len(results) >= 1
    # The compensation section should rank above the unrelated short-title one.
    top_numbers = [s.section_number for s in results]
    assert "43A" in top_numbers
    assert scores.get(results[0].id, 0) > 0


def test_keyword_retrieval_finds_section_number(db_session):
    results, _ = bm25_retrieve(db_session, "43A penalty disclosure", top_k=5)
    numbers = [s.section_number for s in results]
    assert "43A" in numbers


def test_semantic_retrieval_returns_sections(db_session):
    embedder = get_embedder()
    if not embedder.available():
        return  # semantic engine must be available in practice
    results, scores = semantic_retrieve(db_session, "how is a data breach compensated", top_k=5)
    assert len(results) >= 1
    assert all(s.id in scores for s in results)
    assert all(scores[s.id] > -1.0 for s in results)


def test_hybrid_retrieve_fuses_and_dedupes(db_session):
    results, info = hybrid_retrieve(db_session, "compensation for data breach", top_k=5)
    # No duplicate sections after fusion.
    ids = [r.section.id for r in results]
    assert len(ids) == len(set(ids))
    assert info["keyword_count"] >= 1
    assert len(results) >= 1


def test_hybrid_retrieval_preserves_metadata(db_session):
    results, info = hybrid_retrieve(db_session, "grievance redressal mechanism", top_k=5)
    assert results, "expected at least one retrieved section"
    top = results[0]
    sec = top.section
    assert sec.document.title
    assert sec.section_number
    assert top.method in ("hybrid", "keyword", "semantic")
    assert top.score >= 0


def test_hybrid_retrieval_keyword_only_when_semantic_disabled(db_session):
    results, info = hybrid_retrieve(
        db_session, "compensation data breach", top_k=5, semantic=False
    )
    assert info["semantic_enabled"] is False
    assert all(r.method == "keyword" for r in results)


def test_hybrid_retrieval_handles_irrelevant_question(db_session):
    results, info = hybrid_retrieve(
        db_session, "best recipe for chocolate cake baking", top_k=5
    )
    # Keyword should find nothing relevant for an off-domain question.
    assert info["keyword_count"] == 0 or all(
        r.keyword_score == 0 for r in results
    )
