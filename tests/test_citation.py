"""Tests for citation formatting and verification."""

from backend.app.citation import (
    build_citation,
    extract_citations_from_text,
    format_citation_label,
    verify_citation,
    verify_citations,
)


def test_format_citation_label_act():
    label = format_citation_label("Information Technology Act, 2000", "43A")
    assert label == "Information Technology Act, 2000 – Section 43A"


def test_format_citation_label_rule():
    label = format_citation_label("Some Rules, 2021", "Rule 3")
    assert label == "Some Rules, 2021 – Rule 3"


def test_extract_citations_from_text():
    text = (
        "According to [Source: Synthetic Example Act, 2000 – Section 43A] and "
        "[Synthetic Example Rules, 2021 – Rule 5], these provisions apply."
    )
    cites = extract_citations_from_text(text)
    assert len(cites) == 2
    assert "Section 43A" in cites[0]
    assert "Rule 5" in cites[1]


def test_verify_citation_exists(db_session):
    raw = "Synthetic Example Act, 2000 – Section 43A"
    cit = verify_citation(db_session, raw)
    assert cit is not None
    assert cit["section_id"]
    assert cit["document_title"] == "Synthetic Example Act, 2000"
    assert cit["section_number"] == "43A"


def test_verify_citation_rule_exists(db_session):
    raw = "[Synthetic Example Rules, 2021 – Rule 5]"
    cit = verify_citation(db_session, raw)
    assert cit is not None
    assert cit["section_number"] == "Rule 5"
    assert cit["doc_type"] == "rules"


def test_verify_invalid_citation_rejected(db_session):
    # Invented section that is not in the corpus.
    raw = "Synthetic Example Act, 2000 – Section 999"
    assert verify_citation(db_session, raw) is None


def test_verify_citation_without_section_number_rejected(db_session):
    assert verify_citation(db_session, "Synthetic Example Act, 2000") is None
    assert verify_citation(db_session, "no citation here") is None


def test_verify_citations_dedupes(db_session):
    raws = [
        "Synthetic Example Act, 2000 – Section 43A",
        "[Source: Synthetic Example Act, 2000 – Section 43A]",
        "Synthetic Example Act, 2000 – Section 43C",
    ]
    verified, rejected = verify_citations(db_session, raws)
    assert len(verified) == 2  # 43A once, 43C once
    assert rejected == []
    assert all(c["section_id"] for c in verified)


def test_verify_citations_rejects_unknown(db_session):
    raws = [
        "Synthetic Example Act, 2000 – Section 43A",
        "Synthetic Example Act, 2000 – Section 888",
    ]
    verified, rejected = verify_citations(db_session, raws)
    assert len(verified) == 1
    assert len(rejected) == 1
    assert "888" in rejected[0]


def test_build_citation_preserves_metadata(db_session):
    from backend.app.models import Section

    row = db_session.query(Section).filter(Section.section_number == "43A").first()
    cit = build_citation(row)
    assert cit["document_title"] == "Synthetic Example Act, 2000"
    assert cit["section_number"] == "43A"
    assert cit["excerpt"]
    assert cit["citation_label"]
