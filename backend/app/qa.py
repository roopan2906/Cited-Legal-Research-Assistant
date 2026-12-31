"""
Question-answering pipeline (Day 1 thin slice + Day 2 upgrades).

Day 2 upgrades:
  * Hybrid retrieval (BM25 keyword + local semantic) via `retrieval.py`.
  * Strict citation verification via `citation.py` – every citation shown to
    the user is confirmed to exist in the corpus; invented citations are
    rejected.
  * Evidence-based refusal: when the corpus does not support an answer we
    refuse AND return the closest matching sections for transparency.

The pipeline never fabricates legal sections or citations.
"""

from __future__ import annotations

import json
import re
from typing import List, Optional

import httpx
from sqlalchemy.orm import Session

from backend.app.citation import build_citation, extract_citations_from_text, verify_citations
from backend.app.config import settings
from backend.app.embeddings import get_embedder
from backend.app.models import Answer, Section, Thread
from backend.app.retrieval import RetrievedSection, hybrid_retrieve

# Minimum semantic cosine score that counts as "relevant" evidence when a
# real (MiniLM) semantic model is in use.
_SEMANTIC_THRESHOLD = 0.25
# How many closest sections to surface when refusing.
_CLOSEST_K = 3
# How many sections to cite / use as context.
_TOP_K = 5


def _section_to_dict(rs: RetrievedSection) -> dict:
    sec: Section = rs.section
    return {
        "section_id": sec.id,
        "document_title": sec.document.title,
        "doc_type": sec.document.doc_type,
        "section_number": sec.section_number,
        "citation_label": sec.citation_label,
        "heading": sec.heading or "",
        "excerpt": (sec.body or "")[:600].strip(),
        "score": round(rs.score, 4),
        "method": rs.method,
    }


def _call_gemini(question: str, sections: List[Section]) -> str:
    context_blocks = []
    for sec in sections:
        context_blocks.append(f"[{sec.citation_label}] {sec.heading}\n{sec.body[:1800]}")
    context_text = "\n\n---\n\n".join(context_blocks)

    prompt = (
        "You are a careful legal research assistant for Indian IT and Data "
        "Protection law.\n"
        "Answer ONLY using the provided legal sections below.\n"
        "When you rely on a section, cite it inline in this exact format: "
        "[Source: <document title> – Section X] (use '– Rule X' for rules).\n"
        "If the provided sections do not support a reliable answer, say clearly "
        "that the corpus does not contain enough information.\n"
        "Do NOT invent sections, rules, or citations that are not in the "
        "provided sources.\n\n"
        f"LEGAL SOURCES:\n{context_text}\n\n"
        f"QUESTION: {question}\n\n"
        "ANSWER:"
    )

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.GEMINI_MODEL}:generateContent?key={settings.GEMINI_API_KEY}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.1},
    }
    with httpx.Client(timeout=30.0) as client:
        response = client.post(url, json=payload)
        response.raise_for_status()
        data = response.json()
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()


def _extractive_answer(citations: List[dict]) -> str:
    lines = [
        "GEMINI_API_KEY is not configured, so below is an extractive summary "
        "of the matching legal provisions found in the corpus:\n"
    ]
    for c in citations:
        lines.append(f"[{c['citation_label']}] {c['heading']}".rstrip())
        lines.append(c["excerpt"])
        lines.append("")
    return "\n".join(lines).strip()


def answer_question(db: Session, question: str, thread_id: Optional[int] = None) -> Answer:
    """Run the cited Q&A pipeline and persist the result in SQLite.

    Returns an Answer row with transient attributes used by the API layer:
      _retrieval_mode, _embedding_status, _closest (list[dict]),
      _verified_citations, _rejected_citations, _mode.
    """
    if thread_id:
        thread = db.query(Thread).filter(Thread.id == thread_id).first()
    else:
        thread = None
    if not thread:
        thread = Thread(title=question[:80])
        db.add(thread)
        db.flush()

    embedder = get_embedder()
    semantic_enabled = embedder.available()

    results: List[RetrievedSection]
    info: dict
    results, info = hybrid_retrieve(db, question, top_k=_TOP_K, semantic=semantic_enabled)

    closest = [_section_to_dict(rs) for rs in results[:_CLOSEST_K]]

    best_kw = max((rs.keyword_score for rs in results), default=0.0)
    best_sem = max((rs.semantic_score for rs in results), default=0.0)

    # Evidence decision: keyword overlap is always reliable evidence.
    # Semantic similarity only counts as standalone evidence when a real
    # (MiniLM) semantic model is in use; the offline lexical fallback's
    # "semantic" scores are just bag-of-words overlap, so they must not
    # override a null keyword match (which would let off-domain questions
    # through on hash-collision noise).
    has_support = (
        best_kw > 0
        or (embedder.status == "minilm" and best_sem >= _SEMANTIC_THRESHOLD)
    )

    # ---- Evidence-based refusal ----
    if not has_support:
        refusal_msg = (
            "I couldn't find sufficient supporting information in the available "
            "legal documents to provide a reliable answer."
        )
        ans = Answer(
            thread_id=thread.id,
            question=question,
            answer_text=refusal_msg,
            citations_json="[]",
            refused=True,
        )
        db.add(ans)
        db.commit()
        db.refresh(ans)
        ans._retrieval_mode = info.get("mode", "keyword-only")
        ans._embedding_status = embedder.status
        ans._closest = closest
        ans._verified_citations = []
        ans._rejected_citations = []
        ans._mode = "refusal"
        return ans

    # ---- Supported: build verified citations from retrieved sections ----
    retrieved_sections = [rs.section for rs in results]
    base_citations = [build_citation(sec) for sec in retrieved_sections]
    verified_citations = base_citations
    rejected: List[str] = []

    gemini_key_ok = bool(settings.GEMINI_API_KEY) and settings.GEMINI_API_KEY != "your_gemini_api_key_here"

    if gemini_key_ok:
        try:
            raw = _call_gemini(question, retrieved_sections)
            # Verify any citations the model produced against the corpus.
            raw_cites = extract_citations_from_text(raw)
            verified, rejected = verify_citations(db, raw_cites)
            # Prefer the model's own verified citations, but always fall back
            # to the retrieved sections so the user still gets sources.
            if verified:
                verified_citations = verified
            answer_text = raw
            mode = "gemini"
        except Exception as exc:
            answer_text = (
                f"Gemini API call failed ({exc}). Here are the most relevant "
                f"sections found in the local corpus:\n\n"
                + "\n".join(f"- [{c['citation_label']}] {c['heading']}" for c in base_citations)
            )
            mode = "local-extractive"
    else:
        answer_text = _extractive_answer(base_citations)
        mode = "local-extractive"

    ans = Answer(
        thread_id=thread.id,
        question=question,
        answer_text=answer_text,
        citations_json=json.dumps(verified_citations),
        refused=False,
    )
    db.add(ans)
    db.commit()
    db.refresh(ans)
    ans._retrieval_mode = info.get("mode", "keyword-only")
    ans._embedding_status = embedder.status
    ans._closest = closest
    ans._verified_citations = verified_citations
    ans._rejected_citations = rejected
    ans._mode = mode
    return ans
