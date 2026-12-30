"""
Citation formatting and verification (Day 2).

Every citation shown to the user MUST correspond to a real Section / Rule
record in the database. This module:

  * Formats a stable, human-readable citation label, e.g.
        "Information Technology Act, 2000 – Section 43A"
  * Verifies a citation string (e.g. one extracted from a generated answer)
    against the corpus, rejecting anything that does not exist.
  * De-duplicates citations and preserves source metadata.

If the LLM invents a section that is not in the corpus, we quietly drop it
and never present it as a verified source.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from backend.app.models import Document, Section

# A citation lives inside square brackets inside generated text:
#   [Source: Information Technology Act, 2000 – Section 43A]
#   [IT Act 2000, Section 43A]
_CITATION_RE = re.compile(r"\[([^\]]{3,160})\]")


def format_citation_label(document_title: str, section_number: str) -> str:
    """Build a canonical, display-ready citation label.

    `section_number` is stored as "43A" (act) or "Rule 3" (rules).
    """
    if section_number.lower().startswith("rule"):
        label = section_number
    elif section_number.lower().startswith("section"):
        label = section_number
    else:
        label = f"Section {section_number}"
    return f"{document_title} – {label}"


def build_citation(section: Section, excerpt_chars: int = 600) -> Dict[str, object]:
    """Turn a Section DB row into a verified citation payload for the API."""
    doc: Document = section.document
    return {
        "section_id": section.id,
        "document_title": doc.title,
        "doc_type": doc.doc_type,
        "section_number": section.section_number,
        "citation_label": section.citation_label,
        "heading": section.heading or "",
        "excerpt": (section.body or "")[:excerpt_chars].strip(),
    }


def extract_citations_from_text(text: str) -> List[str]:
    """Pull every bracketed citation candidate out of generated answer text."""
    return [m.group(1).strip() for m in _CITATION_RE.finditer(text or "")]


def _parse_citation_target(raw: str) -> Tuple[Optional[str], Optional[str]]:
    """Parse a citation string into (document_title_hint, section_number).

    Returns (None, None) when no section/rule number can be found.
    `section_number` is normalized to "43A" or "Rule 3".
    """
    if not raw:
        return None, None
    s = re.sub(r"^source\s*:\s*", "", raw.strip(), flags=re.IGNORECASE)

    m = re.search(r"(section|rule)\s*(\d+[A-Za-z]?)", s, re.IGNORECASE)
    if not m:
        return None, None
    num = m.group(2).upper()
    label = f"Rule {num}" if m.group(1).lower() == "rule" else num

    # Best-effort document title hint: text before a dash / comma.
    title = re.split(r"[–\-,]|\n", s)[0].strip()
    title = re.sub(r"(section|rule)\s*\d+[A-Za-z]?\s*$", "", title, flags=re.IGNORECASE).strip()
    return (title or None), label


def verify_citation(db: Session, raw: str) -> Optional[Dict[str, object]]:
    """Verify a single citation string against the corpus.

    Returns a verified citation dict, or None if it does not exist.
    """
    title_hint, label = _parse_citation_target(raw)
    if not label:
        return None

    query = db.query(Section)
    if title_hint:
        query = query.join(Section.document).filter(Document.title.ilike(f"%{title_hint}%"))
    candidate = query.filter(Section.section_number == label).first()

    # Fallback: match purely on section number across all documents.
    if candidate is None:
        candidate = db.query(Section).filter(Section.section_number == label).first()

    if candidate is None:
        return None
    return build_citation(candidate)


def verify_citations(db: Session, raw_citations: List[str]) -> Tuple[List[Dict[str, object]], List[str]]:
    """Verify a list of citation strings.

    Returns (verified_citations, rejected_raw_strings).
    Verified citations are de-duplicated by section id and keep source order.
    """
    verified: List[Dict[str, object]] = []
    rejected: List[str] = []
    seen = set()
    for raw in raw_citations:
        cit = verify_citation(db, raw)
        if cit is None:
            rejected.append(raw)
        else:
            sid = cit["section_id"]
            if sid not in seen:
                seen.add(sid)
                verified.append(cit)
    return verified, rejected
