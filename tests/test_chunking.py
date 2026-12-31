"""Tests for the improved section-aware chunker (Day 2)."""

from backend.app.parser import chunk_section_text


def test_short_section_not_split():
    chunks = chunk_section_text("This is a short provision. It stays in one chunk.")
    assert len(chunks) == 1


def test_long_section_splits_with_sentence_awareness():
    # Build a long section with clear sentence boundaries.
    body = " ".join(
        f"Sentence number {i} covers the obligations of a fictitious controller."
        for i in range(40)
    )
    chunks = chunk_section_text(body, max_chars=150, overlap=20)
    assert len(chunks) > 1
    assert all(len(c) <= 150 + 20 for c in chunks)  # overlap may add a few chars


def test_overlap_preserves_context_between_chunks():
    body = " ".join(
        f"Unique token{i} describes a distinct legal obligation of a controller."
        for i in range(30)
    )
    chunks = chunk_section_text(body, max_chars=120, overlap=25)
    assert len(chunks) > 1
    # The last part of chunk N should appear at the start of chunk N+1.
    tail_tokens = chunks[0].split()[-5:]
    next_text = chunks[1]
    assert any(t in next_text for t in tail_tokens)


def test_no_chunk_exceeds_max_chars_roughly():
    body = "plain words " * 200
    chunks = chunk_section_text(body, max_chars=100, overlap=10, sentence_aware=False)
    assert len(chunks) > 1
    # Fixed-window fallback: each chunk <= max_chars (+ overlap tail seeded
    # only on the *next* chunk boundary in the char-window path).
    assert all(len(c) <= 110 for c in chunks)


def test_empty_input_returns_empty():
    assert chunk_section_text("") == []
    assert chunk_section_text("   \n  ") == []


def test_single_sentence_longer_than_window_is_broken():
    body = "a" * 400  # no sentence boundaries, single run of characters
    chunks = chunk_section_text(body, max_chars=100, overlap=10)
    assert len(chunks) > 1
    assert all(len(c) <= 100 for c in chunks)


def test_chunks_preserve_original_text_unaltered():
    body = (
        "A fictitious controller must protect personal data. "
        "A breach triggers a compensation liability under this provision."
    )
    chunks = chunk_section_text(body, max_chars=2000)
    assert chunks == [body]  # short section kept verbatim
