from backend.app.parser import chunk_section_text, parse_legal_sections


def test_parse_legal_sections_extracts_numbered_sections():
    sample = (
        "1. Short title and commencement.\n"
        "This Act may be called the Example Act.\n\n"
        "43A. Compensation for failure to protect data.\n"
        "Placeholder body text for parser testing purposes only.\n"
    )
    sections = parse_legal_sections(sample)
    assert len(sections) == 2
    assert sections[0].section_number == "1"
    assert sections[0].heading == "Short title and commencement."
    assert sections[1].section_number == "43A"
    assert "Placeholder body text" in sections[1].body


def test_parse_legal_sections_handles_empty_input():
    assert parse_legal_sections("   \n\t  ") == []


def test_chunk_section_text_splits_long_text():
    long_text = "word " * 400
    chunks = chunk_section_text(long_text, max_chars=500, overlap=50)
    assert len(chunks) > 1
    assert all(len(c) <= 500 for c in chunks)
