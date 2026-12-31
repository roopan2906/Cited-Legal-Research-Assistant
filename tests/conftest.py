"""Shared pytest fixtures for Day 2 tests.

Tests use synthetic, clearly-labelled legal-style text — never real Indian
law. No live Gemini key and no internet access is required: the embedding
engine falls back to the offline lexical embedder automatically.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.database import Base
from backend.app.models import Chunk, Document, Section
from backend.app.embeddings import get_embedder

# A clearly synthetic, fictitious legal corpus for testing only.
SYNTHETIC_ACT = {
    "slug": "synthetic_example_act_2000",
    "title": "Synthetic Example Act, 2000",
    "doc_type": "act",
    "sections": [
        (
            "1",
            "Short title and commencement.",
            "This fictitious act may be called the Synthetic Example Act. "
            "It provides for data protection obligations of fictitious entities "
            "operating in a test jurisdiction.",
        ),
        (
            "43A",
            "Compensation for failure to protect data.",
            "A fictitious data controller that fails to protect personal data "
            "shall be liable to pay compensation for the damage caused to the "
            "data principal. The compensation shall be determined based on the "
            "nature and severity of the data breach.",
        ),
        (
            "43C",
            "Penalty for improper disclosure.",
            "Whoever improperly discloses personal data shall be punished with "
            "a fine. The amount of the fine depends on the nature of the "
            "improper disclosure and the harm caused to the data principal.",
        ),
    ],
}

SYNTHETIC_RULES = {
    "slug": "synthetic_example_rules_2021",
    "title": "Synthetic Example Rules, 2021",
    "doc_type": "rules",
    "sections": [
        (
            "Rule 3",
            "Due diligence by an intermediary.",
            "An intermediary shall perform due diligence to protect personal "
            "data. This includes encryption, access controls and incident "
            "reporting obligations.",
        ),
        (
            "Rule 5",
            "Grievance redressal mechanism.",
            "Every fictitious data fiduciary shall establish a grievance "
            "redressal mechanism to address complaints from data principals "
            "within a reasonable time.",
        ),
    ],
}


@pytest.fixture(scope="session")
def engine():
    """Shared in-memory SQLite engine for the whole test session.

    StaticPool keeps a single connection so the ASGI TestClient (which may
    run in a worker thread) sees the same database that created the tables.
    """
    eng = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=eng)
    return eng


@pytest.fixture(scope="session")
def db_session(engine):
    """A SQLAlchemy session bound to the test engine, seeded with fixtures."""
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = Session()
    _seed_corpus(session)
    yield session
    session.close()


def _seed_corpus(session) -> None:
    """Insert synthetic documents/sections/chunks with embeddings."""
    embedder = get_embedder()
    for doc_spec in (SYNTHETIC_ACT, SYNTHETIC_RULES):
        doc = Document(
            slug=doc_spec["slug"],
            title=doc_spec["title"],
            doc_type=doc_spec["doc_type"],
            source_file=f"{doc_spec['slug']}.txt",
        )
        session.add(doc)
        session.flush()
        for num, heading, body in doc_spec["sections"]:
            if num.lower().startswith("rule"):
                label = f"{doc_spec['title']} – {num}"
            else:
                label = f"{doc_spec['title']} – Section {num}"
            section = Section(
                document_id=doc.id,
                section_number=num,
                heading=heading,
                body=body,
                citation_label=label,
                order_index=0,
            )
            session.add(section)
            session.flush()
            # Chunk the body (one chunk per section is enough for tests).
            chunk_text = f"{heading}\n{body}"
            chunk = Chunk(section_id=section.id, chunk_index=0, text=chunk_text)
            if embedder.available():
                vec = embedder.encode(chunk_text)
                if vec is not None:
                    chunk.embedding_json = json.dumps(vec.tolist())
            session.add(chunk)
    session.commit()
