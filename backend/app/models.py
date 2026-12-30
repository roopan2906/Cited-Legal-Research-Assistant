from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Boolean, Table
from sqlalchemy.orm import relationship

from backend.app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


# Association table linking a research Thread to a pinned legal Section.
# A separate association table (rather than a foreign key on Section) keeps
# Section records clean and lets the same section be pinned in multiple
# threads without duplicating data.
pinned_sections = Table(
    "pinned_sections",
    Base.metadata,
    Column(
        "thread_id",
        Integer,
        ForeignKey("threads.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "section_id",
        Integer,
        ForeignKey("sections.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("pinned_at", DateTime(timezone=True), default=utcnow),
)


class Document(Base):
    """Represents a legal Act or Rule set (e.g., IT Act, 2000)."""

    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    slug = Column(String(120), unique=True, index=True, nullable=False)
    title = Column(String(255), nullable=False)
    doc_type = Column(String(50), default="act")  # "act" or "rules"
    source_file = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    sections = relationship("Section", back_populates="document", cascade="all, delete-orphan")


class Section(Base):
    """Represents a parsed legal section or rule within a Document."""

    __tablename__ = "sections"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False, index=True)
    section_number = Column(String(50), nullable=False, index=True)  # e.g., "43A", "66", "Rule 3"
    heading = Column(String(500), default="")
    body = Column(Text, nullable=False)
    citation_label = Column(String(255), nullable=False)  # e.g., "IT Act, 2000, Section 43A"
    order_index = Column(Integer, default=0)

    document = relationship("Document", back_populates="sections")
    chunks = relationship("Chunk", back_populates="section", cascade="all, delete-orphan")


class Chunk(Base):
    """Searchable text chunk linked to a specific legal Section.

    `embedding_json` stores the local embedding vector for this chunk
    (JSON list of floats) used by semantic retrieval. It is nullable so the
    system still works (keyword-only) when embeddings cannot be generated.
    """

    __tablename__ = "chunks"

    id = Column(Integer, primary_key=True, index=True)
    section_id = Column(Integer, ForeignKey("sections.id"), nullable=False, index=True)
    chunk_index = Column(Integer, default=0)
    text = Column(Text, nullable=False)
    embedding_json = Column(Text, nullable=True)  # JSON list[float] or NULL

    section = relationship("Section", back_populates="chunks")


class Thread(Base):
    """A saved legal research thread containing one or more Q&A turns and
    pinned legal sections (a research matter)."""

    __tablename__ = "threads"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False, default="New Research Thread")
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    answers = relationship("Answer", back_populates="thread", cascade="all, delete-orphan")
    pinned_sections = relationship(
        "Section",
        secondary=pinned_sections,
        order_by="Section.order_index",
    )


class Answer(Base):
    """A question and its cited answer within a research Thread."""

    __tablename__ = "answers"

    id = Column(Integer, primary_key=True, index=True)
    thread_id = Column(Integer, ForeignKey("threads.id"), nullable=False, index=True)
    question = Column(Text, nullable=False)
    answer_text = Column(Text, nullable=False)
    citations_json = Column(Text, default="[]")  # JSON list of cited section objects
    refused = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    thread = relationship("Thread", back_populates="answers")
