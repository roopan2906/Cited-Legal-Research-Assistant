"""Tests for the local embedding engine and its offline fallback."""

import numpy as np

from backend.app.embeddings import Embedder, cosine_similarity, get_embedder


def test_embedder_is_available_without_internet():
    """The embedder must always be available: MiniLM or offline fallback."""
    e = get_embedder()
    assert e.available()
    assert e.status in ("minilm", "lexical-fallback")
    assert e.dimension > 0


def test_lexical_embedding_is_deterministic():
    e = get_embedder()
    v1 = e.encode("data protection obligation for a controller")
    v2 = e.encode("data protection obligation for a controller")
    assert v1.shape == v2.shape
    # Same text -> identical embedding.
    assert np.allclose(v1, v2, atol=1e-5)


def test_lexical_embedding_is_normalized():
    e = get_embedder()
    v = e.encode("data protection penalty fine")
    norm = float(np.linalg.norm(v))
    assert abs(norm - 1.0) < 1e-4


def test_cosine_similarity_prefers_shared_vocabulary():
    e = get_embedder()
    q = e.encode("compensation for data breach")
    c1 = e.encode("compensation for a data breach shall be paid")
    c2 = e.encode("the weather is sunny and pleasant today")
    s1 = float(cosine_similarity(q, c1)[0])
    s2 = float(cosine_similarity(q, c2)[0])
    assert s1 > s2


def test_encode_empty_list():
    e = get_embedder()
    v = e.encode([])
    assert v.shape[0] == 0


def test_fallback_status_reason_is_populated_when_not_minilm():
    e = get_embedder()
    if e.status != "minilm":
        assert e.load_reason
        assert "lexical" in e.engine_name or "fallback" in e.engine_name
