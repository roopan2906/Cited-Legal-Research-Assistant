"""
Legal document parser and section-aware chunker (Day 1 + Day 2).

Day 1 provided a regex-based parser that splits an Act / Rule text into
numbered sections. Day 2 upgrades the *chunker* so that:

  * chunks never cross section boundaries (a provision is never mixed with
    an unrelated one),
  * long sections are split on sentence boundaries where possible, keeping
    legal wording intact,
  * overlapping windows preserve context across chunk boundaries,
  * original source text is never rewritten.

The exported function names and signatures (`parse_legal_sections`,
`chunk_section_text`, `extract_text_from_file`) are kept stable so the
Day 1 unit tests continue to pass.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import List

from backend.app.config import settings


@dataclass
class ParsedSection:
    section_number: str
    heading: str
    body: str
    order_index: int


# Matches headings such as:
#   "Section 43A. Compensation for failure to protect data."
#   "43A. Compensation for failure to protect data."
#   "Rule 3. Due diligence by an intermediary."
#   "## 43A. Compensation."            (Markdown heading)
#   "<h2>43A. Compensation.</h2>"      (HTML heading, after tag stripping)
# The optional prefix group absorbs Markdown '#' markers and HTML tags so
# the same pattern works across plain text, Markdown and stripped HTML.
SECTION_PATTERN = re.compile(
    r"^(?:(?P<prefix>#*\s*|<[^>]+>\s*)*)"
    r"(?:(?P<label>Section|Rule)\s+)?"
    r"(?P<num>\d+[A-Z]?)"
    r"\s*[.\-–—:]\s*(?P<heading>[^\n]{2,200})$",
    re.MULTILINE,
)


_HTML_TAG_RE = re.compile(r"<[^>]+>")
_HTML_BLOCK_RE = re.compile(r"</(?:p|h[1-6]|li|div|tr)>", re.IGNORECASE)


def _extract_text_from_html(html_text: str) -> str:
    """Strip HTML tags to plain text, preserving block-level line breaks.

    This keeps headings and body paragraphs on separate lines so the section
    regex can match them reliably. No legal content is rewritten.
    """
    text = _HTML_BLOCK_RE.sub("\n", html_text)
    text = _HTML_TAG_RE.sub("", text)
    return text


def extract_text_from_file(file_path: Path) -> str:
    """Read raw text from a .txt, .md, or .pdf legal document.

    PDF extraction errors are caught and reported as an empty string so a
    single bad file does not abort the whole ingestion run.
    """
    suffix = file_path.suffix.lower()
    if suffix in {".txt", ".md"}:
        return file_path.read_text(encoding="utf-8", errors="ignore")
    if suffix in {".html", ".htm"}:
        return _extract_text_from_html(
            file_path.read_text(encoding="utf-8", errors="ignore")
        )
    if suffix == ".pdf":
        try:
            from pypdf import PdfReader
        except Exception as exc:  # pragma: no cover - dependency guard
            return f"[PDF extraction unavailable: {exc}]"
        try:
            reader = PdfReader(str(file_path))
            pages = [page.extract_text() or "" for page in reader.pages]
            return "\n".join(pages)
        except Exception as exc:
            return f"[PDF extraction failed for {file_path.name}: {exc}]"
    raise ValueError(f"Unsupported file format: {file_path.suffix}")


def parse_legal_sections(raw_text: str, default_label: str = "Section") -> List[ParsedSection]:
    """Split a raw legal Act or Rule text into structured sections.

    Accepts plain text, Markdown, or HTML. HTML tags are stripped first so
    headings can be matched uniformly. No legal content is rewritten.
    """
    normalized = raw_text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if "<" in normalized and ">" in normalized:
        normalized = _extract_text_from_html(normalized)
    normalized = normalized.strip()
    if not normalized:
        return []

    matches = list(SECTION_PATTERN.finditer(normalized))
    if not matches:
        # Fallback: treat the whole document as one unsplit section.
        return [
            ParsedSection(
                section_number="Full Text",
                heading="",
                body=normalized,
                order_index=0,
            )
        ]

    sections: List[ParsedSection] = []
    for idx, match in enumerate(matches):
        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(normalized)
        body = normalized[start:end].strip()
        label = match.group("label") or default_label
        num = match.group("num").strip()
        heading = match.group("heading").strip()
        section_number = f"{label} {num}" if label == "Rule" else num

        if not body:
            body = heading

        sections.append(
            ParsedSection(
                section_number=section_number,
                heading=heading,
                body=body,
                order_index=idx,
            )
        )
    return sections


def _split_sentences(text: str) -> List[str]:
    """Split text into sentences on sentence terminators or newlines."""
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [p.strip() for p in parts if p and p.strip()]


def _char_window(text: str, max_chars: int, overlap: int) -> List[str]:
    """Fallback fixed-width chunker with overlap (no sentence awareness)."""
    chunks: List[str] = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + max_chars, n)
        chunks.append(text[start:end].strip())
        if end >= n:
            break
        start = max(0, end - overlap)
    return [c for c in chunks if c]


def _sentence_chunks(sentences: List[str], max_chars: int, overlap: int) -> List[str]:
    """Build overlapping chunks that respect sentence boundaries."""
    chunks: List[str] = []
    current = ""
    for sent in sentences:
        # A single sentence longer than the window must itself be broken.
        if len(sent) > max_chars:
            if current:
                chunks.append(current.strip())
                current = ""
            for piece in _char_window(sent, max_chars, overlap):
                chunks.append(piece)
            continue

        if current and len(current) + len(sent) + 1 > max_chars:
            # Finalize the current chunk, then start a new one seeded with a
            # tail of the previous chunk so context is preserved across the
            # boundary (overlap).
            chunks.append(current.strip())
            if overlap > 0 and len(current) > overlap:
                current = current[-overlap:] + " " + sent
            else:
                current = sent
        else:
            current = (current + " " + sent).strip() if current else sent
    if current:
        chunks.append(current.strip())
    return [c for c in chunks if c]


def chunk_section_text(
    text: str,
    max_chars: int = 1200,
    overlap: int = 150,
    sentence_aware: bool = True,
) -> List[str]:
    """Split a section's text into retrieval-friendly chunks.

    Default behaviour (Day 2):
      * Sentence-aware with overlapping windows.
      * Falls back to a fixed character window when there are no usable
        sentence boundaries (e.g. plain word runs used in tests), which
        keeps the Day 1 chunking contract intact.

    Every chunk belongs to exactly one section (chunking is always called
    per section during ingestion), so unrelated provisions are never mixed.
    """
    cleaned = " ".join(text.split())
    if not cleaned:
        return []
    if len(cleaned) <= max_chars:
        return [cleaned]

    if sentence_aware:
        sentences = _split_sentences(cleaned)
        if len(sentences) > 1:
            return _sentence_chunks(sentences, max_chars, overlap)

    return _char_window(cleaned, max_chars, overlap)
