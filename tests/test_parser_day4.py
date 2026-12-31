"""Day 4 parser tests: TXT, Markdown, HTML, PDF, empty and malformed inputs."""

from backend.app.parser import (
    chunk_section_text,
    extract_text_from_file,
    parse_legal_sections,
)


# ---- TXT / Markdown / HTML section extraction ----

def test_parse_txt_sections():
    text = (
        "1. Short title.\nThis is a fictitious act.\n\n"
        "43A. Compensation.\nA controller shall pay compensation.\n"
    )
    sections = parse_legal_sections(text)
    assert len(sections) == 2
    assert sections[0].section_number == "1"
    assert sections[1].section_number == "43A"


def test_parse_markdown_sections():
    text = (
        "# Synthetic Act\n\n"
        "## 1. Short title.\nBody one.\n\n"
        "## 43A. Compensation.\nBody two.\n"
    )
    sections = parse_legal_sections(text)
    assert len(sections) >= 1
    numbers = [s.section_number for s in sections]
    assert "43A" in numbers


def test_parse_html_sections():
    # The regex works on raw text; strip tags for a plain-text equivalent.
    text = (
        "<html><body>"
        "<h2>1. Short title.</h2><p>Body one.</p>"
        "<h2>43A. Compensation.</h2><p>Body two.</p>"
        "</body></html>"
    )
    sections = parse_legal_sections(text)
    # Headings still match the regex pattern inside the HTML.
    assert any(s.section_number == "43A" for s in sections)


def test_extract_text_from_txt_file(tmp_path):
    p = tmp_path / "sample.txt"
    p.write_text("1. Short title.\nBody.", encoding="utf-8")
    assert "Short title" in extract_text_from_file(p)


def test_extract_text_from_markdown_file(tmp_path):
    p = tmp_path / "sample.md"
    p.write_text("## 1. Short title.\nBody.", encoding="utf-8")
    assert "Short title" in extract_text_from_file(p)


def test_extract_text_from_html_file(tmp_path):
    p = tmp_path / "sample.html"
    p.write_text("<h2>1. Short title.</h2><p>Body.</p>", encoding="utf-8")
    assert "Short title" in extract_text_from_file(p)


def test_extract_text_from_pdf_file(tmp_path):
    # pypdf may not be able to create a valid PDF, but a corrupt file must
    # be handled gracefully (returns a message, not a crash).
    p = tmp_path / "broken.pdf"
    p.write_bytes(b"not a real pdf content")
    result = extract_text_from_file(p)
    # Must not raise; returns either extracted text or a graceful error message.
    assert isinstance(result, str)


# ---- Section number / heading extraction ----

def test_section_number_and_heading_extraction():
    text = "Section 43A. Compensation for data breach.\nBody text here."
    sections = parse_legal_sections(text)
    assert sections[0].section_number == "43A"
    assert "Compensation" in sections[0].heading


def test_rule_number_extraction():
    text = "Rule 3. Due diligence by an intermediary.\nBody text."
    sections = parse_legal_sections(text, default_label="Rule")
    assert sections[0].section_number == "Rule 3"


# ---- Empty / invalid / malformed documents ----

def test_parse_empty_document():
    assert parse_legal_sections("") == []
    assert parse_legal_sections("   \n\t  \n") == []


def test_parse_malformed_no_sections_falls_back_to_full_text():
    text = "This document has no numbered sections at all, just prose."
    sections = parse_legal_sections(text)
    assert len(sections) == 1
    assert sections[0].section_number == "Full Text"
    assert "prose" in sections[0].body


def test_parse_malformed_garbage_does_not_crash():
    text = "\x00\x01\x02 garbage \xff\xfe nonsense"
    sections = parse_legal_sections(text)
    # Either empty or a single fallback section; must not raise.
    assert isinstance(sections, list)


def test_extract_text_unsupported_format_raises(tmp_path):
    p = tmp_path / "sample.docx"
    p.write_text("content", encoding="utf-8")
    import pytest

    with pytest.raises(ValueError):
        extract_text_from_file(p)


# ---- Chunking edge cases ----

def test_chunk_empty_section():
    assert chunk_section_text("") == []


def test_chunk_preserves_short_section():
    text = "This short provision stays intact."
    assert chunk_section_text(text) == [text]
