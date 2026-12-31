"""
Research thread management (Day 3).

Provides create / list / retrieve / update for research threads and
pin/unpin/list for legal sections pinned to a thread. Pinning uses the
`pinned_sections` association table (see `models.py`), keeping Section
records untouched and preventing cross-thread data mixing.

Asking a question within a thread reuses the existing `answer_question`
pipeline (hybrid retrieval + verified citations + evidence-based refusal).
"""

from __future__ import annotations

import json
from typing import Optional

from sqlalchemy.orm import Session

from backend.app.citation import build_citation
from backend.app.models import Answer, Document, Section, Thread
from backend.app.qa import answer_question


def _iso(dt) -> str:
    return dt.isoformat() if dt else ""


def _thread_summary(db: Session, thread: Thread) -> dict:
    return {
        "id": thread.id,
        "title": thread.title,
        "created_at": _iso(thread.created_at),
        "updated_at": _iso(thread.updated_at),
        "answer_count": db.query(Answer).filter(Answer.thread_id == thread.id).count(),
        "pinned_count": len(thread.pinned_sections),
    }


def create_thread(db: Session, title: str) -> Thread:
    thread = Thread(title=title.strip())
    db.add(thread)
    db.commit()
    db.refresh(thread)
    return thread


def list_threads(db: Session) -> list[dict]:
    threads = db.query(Thread).order_by(Thread.updated_at.desc()).all()
    return [_thread_summary(db, t) for t in threads]


def get_thread_detail(db: Session, thread_id: int) -> Optional[dict]:
    thread = db.query(Thread).filter(Thread.id == thread_id).first()
    if not thread:
        return None
    answers = (
        db.query(Answer)
        .filter(Answer.thread_id == thread.id)
        .order_by(Answer.id.asc())
        .all()
    )
    return {
        "id": thread.id,
        "title": thread.title,
        "created_at": _iso(thread.created_at),
        "updated_at": _iso(thread.updated_at),
        "answers": [
            {
                "id": a.id,
                "question": a.question,
                "answer": a.answer_text,
                "refused": a.refused,
                "citations": json.loads(a.citations_json or "[]"),
                "created_at": _iso(a.created_at),
            }
            for a in answers
        ],
        "pinned_sections": [build_citation(s) for s in thread.pinned_sections],
    }


def update_thread_title(db: Session, thread_id: int, title: str) -> Optional[Thread]:
    thread = db.query(Thread).filter(Thread.id == thread_id).first()
    if not thread:
        return None
    thread.title = title.strip()
    db.commit()
    db.refresh(thread)
    return thread


def ask_in_thread(db: Session, thread_id: int, question: str) -> Optional[Answer]:
    """Ask a question within an existing thread (validates the thread exists)."""
    thread = db.query(Thread).filter(Thread.id == thread_id).first()
    if not thread:
        return None
    return answer_question(db, question, thread_id=thread.id)


def pin_section(db: Session, thread_id: int, section_id: int) -> Optional[Thread]:
    """Pin a legal section to a thread (idempotent; validates both records)."""
    thread = db.query(Thread).filter(Thread.id == thread_id).first()
    if not thread:
        return None
    section = db.query(Section).filter(Section.id == section_id).first()
    if not section:
        return None
    # `secondary` relationship ignores duplicates automatically.
    if section not in thread.pinned_sections:
        thread.pinned_sections.append(section)
    db.commit()
    db.refresh(thread)
    return thread


def unpin_section(db: Session, thread_id: int, section_id: int) -> Optional[Thread]:
    thread = db.query(Thread).filter(Thread.id == thread_id).first()
    if not thread:
        return None
    section = db.query(Section).filter(Section.id == section_id).first()
    if section and section in thread.pinned_sections:
        thread.pinned_sections.remove(section)
        db.commit()
        db.refresh(thread)
    return thread


def list_pinned_sections(db: Session, thread_id: int) -> Optional[list[dict]]:
    thread = db.query(Thread).filter(Thread.id == thread_id).first()
    if not thread:
        return None
    return [build_citation(s) for s in thread.pinned_sections]
