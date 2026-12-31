"""
Corpus ingestion script (Day 1 + Day 2).

Usage:
    python3 -m backend.app.ingest

Reads supported legal documents from `data/raw/`, parses them into
sections, splits each section into overlapping chunks, computes local
embeddings for every chunk (when an embedding engine is available), and
stores everything in SQLite. Re-running replaces existing documents by slug.
"""

from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.database import Base, SessionLocal, engine
from backend.app.embeddings import get_embedder
from backend.app.models import Chunk, Document, Section
from backend.app.parser import chunk_section_text, extract_text_from_file, parse_legal_sections


def _infer_doc_meta(file_path: Path) -> tuple[str, str, str]:
    slug = file_path.stem.lower().replace(" ", "_")
    title = file_path.stem.replace("_", " ").replace("-", " ").title()
    doc_type = "rules" if "rule" in slug else "act"
    return slug, title, doc_type


def ingest_directory(raw_dir: Path, db: Session) -> dict:
    embedder = get_embedder()
    embedding_ready = embedder.available()

    if not raw_dir.exists():
        return {
            "documents_ingested": 0,
            "sections_ingested": 0,
            "chunks_ingested": 0,
            "embedding_engine": embedder.status,
            "message": f"{raw_dir} does not exist",
        }

    files = sorted(
        p
        for p in raw_dir.iterdir()
        if p.is_file() and p.suffix.lower() in {".txt", ".md", ".pdf"} and p.name.lower() != "readme.md"
    )
    docs_count = 0
    sections_count = 0
    chunks_count = 0

    for file_path in files:
        slug, title, doc_type = _infer_doc_meta(file_path)
        raw_text = extract_text_from_file(file_path)
        default_label = "Rule" if doc_type == "rules" else "Section"
        parsed_sections = parse_legal_sections(raw_text, default_label=default_label)
        if not parsed_sections:
            continue

        existing = db.query(Document).filter(Document.slug == slug).first()
        if existing:
            db.delete(existing)
            db.flush()

        doc = Document(slug=slug, title=title, doc_type=doc_type, source_file=file_path.name)
        db.add(doc)
        db.flush()

        for parsed in parsed_sections:
            if parsed.section_number.lower().startswith("rule"):
                citation_label = f"{title} – {parsed.section_number}"
            elif parsed.section_number == "Full Text":
                citation_label = f"{title} – Full Text"
            else:
                citation_label = f"{title} – Section {parsed.section_number}"

            section = Section(
                document_id=doc.id,
                section_number=parsed.section_number,
                heading=parsed.heading,
                body=parsed.body,
                citation_label=citation_label,
                order_index=parsed.order_index,
            )
            db.add(section)
            db.flush()

            # Chunk the section body; each chunk stays within this section so
            # unrelated provisions are never mixed.
            full_text = f"{parsed.heading}\n{parsed.body}".strip()
            chunk_texts = chunk_section_text(
                full_text,
                max_chars=settings.CHUNK_MAX_CHARS,
                overlap=settings.CHUNK_OVERLAP,
            )
            for c_idx, chunk_text in enumerate(chunk_texts):
                chunk = Chunk(section_id=section.id, chunk_index=c_idx, text=chunk_text)
                if embedding_ready:
                    vec = embedder.encode(chunk_text)
                    if vec is not None:
                        chunk.embedding_json = json.dumps(vec.tolist())
                db.add(chunk)
                chunks_count += 1
            sections_count += 1

        docs_count += 1

    db.commit()
    return {
        "documents_ingested": docs_count,
        "sections_ingested": sections_count,
        "chunks_ingested": chunks_count,
        "embedding_engine": embedder.status,
        "message": "Ingestion complete" if docs_count else "No legal documents found in data/raw/",
    }


def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        result = ingest_directory(Path(settings.RAW_DATA_DIR), db)
        print(json.dumps(result, indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    main()
