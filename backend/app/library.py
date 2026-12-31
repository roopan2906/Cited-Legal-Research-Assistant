"""
Legal document library (Day 3).

Handles document upload, validation and retrieval, then **reuses the
existing Day 2 ingestion pipeline** (`ingest_directory`) so parsing,
section-aware chunking and embedding generation are not duplicated.

Uploaded files are written into the raw-data directory (`data/raw/`) and
ingested by the same code path used for the bundled sample documents.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.ingest import ingest_directory
from backend.app.models import Document, Section

# Allowed upload extensions and a sane size cap (25 MB).
ALLOWED_EXTENSIONS = {".txt", ".md", ".pdf", ".html", ".htm"}
MAX_UPLOAD_SIZE_BYTES = 25 * 1024 * 1024


class UploadError(Exception):
    """Raised when an uploaded document fails validation."""


def _sanitize_filename(filename: str) -> str:
    """Return a safe filename, stripping directory components and unsafe chars."""
    name = Path(filename).name  # drop any path components
    name = re.sub(r"[^A-Za-z0-9._\- ]", "", name).strip()
    if not name or name in {".", ".."}:
        raise UploadError("Invalid filename")
    return name


def _validate_and_save_upload(raw_bytes: bytes, filename: str, upload_dir: Path) -> Path:
    safe_name = _sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise UploadError(
            f"Unsupported file type '{ext or '(none)'}'. "
            f"Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}."
        )
    if not raw_bytes:
        raise UploadError("Uploaded file is empty.")
    if len(raw_bytes) > MAX_UPLOAD_SIZE_BYTES:
        raise UploadError(
            f"File too large ({len(raw_bytes)} bytes). "
            f"Maximum allowed is {MAX_UPLOAD_SIZE_BYTES} bytes (25 MB)."
        )

    upload_dir.mkdir(parents=True, exist_ok=True)
    dest = upload_dir / safe_name
    dest.write_bytes(raw_bytes)
    return dest


def upload_document(db: Session, raw_bytes: bytes, filename: str) -> dict:
    """Validate, store and ingest a single uploaded document.

    Reuses `ingest_directory`, which handles parsing, chunking, embedding
    and database storage (and replaces any existing document with the same
    slug to avoid duplicate ingestion).
    """
    raw_dir = Path(settings.RAW_DATA_DIR)
    dest = _validate_and_save_upload(raw_bytes, filename, raw_dir)
    result = ingest_directory(raw_dir, db)

    # Find the ingested document that corresponds to this upload.
    slug = dest.stem.lower().replace(" ", "_")
    doc = db.query(Document).filter(Document.slug == slug).first()
    return {
        "filename": dest.name,
        "document_id": doc.id if doc else None,
        "document_title": doc.title if doc else None,
        "ingestion": result,
    }


def get_document_detail(db: Session, document_id: int) -> Optional[dict]:
    """Return a document with its full section list (for the section tree)."""
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        return None
    sections = (
        db.query(Section)
        .filter(Section.document_id == doc.id)
        .order_by(Section.order_index.asc())
        .all()
    )
    return {
        "id": doc.id,
        "slug": doc.slug,
        "title": doc.title,
        "doc_type": doc.doc_type,
        "source_file": doc.source_file,
        "section_count": len(sections),
        "sections": [
            {
                "id": s.id,
                "document_id": s.document_id,
                "section_number": s.section_number,
                "heading": s.heading,
                "citation_label": s.citation_label,
                "order_index": s.order_index,
                "excerpt": (s.body or "")[:400].strip(),
            }
            for s in sections
        ],
    }


def get_section(db: Session, section_id: int) -> Optional[dict]:
    """Return a single section's full original text."""
    sec = db.query(Section).filter(Section.id == section_id).first()
    if not sec:
        return None
    return {
        "id": sec.id,
        "document_id": sec.document_id,
        "document_title": sec.document.title,
        "doc_type": sec.document.doc_type,
        "section_number": sec.section_number,
        "heading": sec.heading,
        "citation_label": sec.citation_label,
        "body": sec.body,
    }


def search_documents(db: Session, query: str, limit: int = 20) -> list[dict]:
    """Search document titles/sections and return matching docs + sections."""
    q = query.strip()
    if not q:
        return []
    results = []
    docs = db.query(Document).order_by(Document.title.asc()).all()
    for doc in docs:
        matched = [
            s
            for s in doc.sections
            if q.lower() in (s.section_number or "").lower()
            or q.lower() in (s.heading or "").lower()
            or q.lower() in (s.body or "").lower()
            or q.lower() in (s.citation_label or "").lower()
        ]
        if matched or q.lower() in (doc.title or "").lower():
            results.append(
                {
                    "document": {
                        "id": doc.id,
                        "slug": doc.slug,
                        "title": doc.title,
                        "doc_type": doc.doc_type,
                        "source_file": doc.source_file,
                        "section_count": len(doc.sections),
                    },
                    "matched_sections": [
                        {
                            "id": s.id,
                            "document_id": s.document_id,
                            "section_number": s.section_number,
                            "heading": s.heading,
                            "citation_label": s.citation_label,
                            "order_index": s.order_index,
                            "excerpt": (s.body or "")[:300].strip(),
                        }
                        for s in matched[:5]
                    ],
                }
            )
        if len(results) >= limit:
            break
    return results
