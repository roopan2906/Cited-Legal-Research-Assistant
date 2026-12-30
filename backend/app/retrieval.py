"""
Hybrid retrieval for the legal research assistant (Day 2).

Combines two complementary signals and fuses them with Reciprocal Rank
Fusion (RRF):

  A. Keyword retrieval  -> Okapi BM25 over section heading / number /
                           citation label / body text. Strong for exact
                           legal terminology and section numbers.

  B. Semantic retrieval -> cosine similarity between the question embedding
                           and pre-computed chunk embeddings (local model).
                           Finds related provisions even when the exact
                           keywords differ.

  C. Hybrid ranking     -> RRF merges the two ranked lists, de-duplicates
                           by section, and returns the best matching legal
                           sections with their source metadata preserved.

If embeddings are unavailable the system transparently degrades to
keyword-only mode (status reported honestly to the caller).
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np
from sqlalchemy.orm import Session

from backend.app.embeddings import cosine_similarity, get_embedder
from backend.app.models import Chunk, Document, Section

# ----- BM25 tuning constants -----
_K1 = 1.5
_B = 0.75
# RRF constant: rank starts at 1, so 1/(K + rank) dampens lower ranks.
_RRF_K = 60

# Common English + legal filler words that add noise to keyword search.
STOPWORDS = {
    "what", "is", "are", "the", "of", "in", "to", "a", "an", "for", "on", "with",
    "and", "or", "by", "under", "does", "do", "how", "can", "about", "when",
    "where", "which", "who", "from", "this", "that", "as", "at", "be", "it",
    "my", "me", "section", "rule", "act", "law", "legal", "please", "explain",
    "tell", "give", "provide", "according", "means", "shall", "any", "not",
}


@dataclass
class RetrievedSection:
    """One legal section surfaced by retrieval, with explainable scores."""

    section: Section
    score: float
    method: str  # "hybrid" | "keyword" | "semantic"
    keyword_score: float = 0.0
    semantic_score: float = 0.0


def _tokenize(text: str) -> List[str]:
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 1 and w not in STOPWORDS]


def _section_text(section: Section) -> str:
    """The full searchable text of a section (metadata + body)."""
    return f"{section.citation_label} {section.heading} {section.body}"


def bm25_retrieve(db: Session, question: str, top_k: int = 16) -> Tuple[List[Section], Dict[int, float]]:
    """Return (ranked_sections, {section_id: bm25_score}) using Okapi BM25."""
    sections = db.query(Section).all()
    if not sections:
        return [], {}

    docs = [_tokenize(_section_text(s)) for s in sections]
    n = len(docs)
    if n == 0:
        return [], {}

    # Document frequency for each term.
    df: Dict[str, int] = {}
    for d in docs:
        for term in set(d):
            df[term] = df.get(term, 0) + 1

    avgdl = sum(len(d) for d in docs) / n
    idf = {t: math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5)) for t in df}
    q_tokens = _tokenize(question)

    scored: List[Tuple[float, Section]] = []
    score_map: Dict[int, float] = {}
    for sec, d in zip(sections, docs):
        score = 0.0
        tf_counts: Dict[str, int] = {}
        for t in d:
            tf_counts[t] = tf_counts.get(t, 0) + 1
        for qt in set(q_tokens):
            if qt not in idf:
                continue
            f = tf_counts.get(qt, 0)
            if f == 0:
                continue
            denom = f * (1 - _B + _B * (len(d) / avgdl))
            score += idf[qt] * (f * (_K1 + 1)) / (f + _K1 * denom)
        if score > 0:
            scored.append((score, sec))
            score_map[sec.id] = score

    scored.sort(key=lambda x: x[0], reverse=True)
    return [sec for _, sec in scored[:top_k]], score_map


def semantic_retrieve(db: Session, question: str, top_k: int = 16) -> Tuple[List[Section], Dict[int, float]]:
    """Return (ranked_sections, {section_id: cosine_score}) via chunk embeddings."""
    embedder = get_embedder()
    if not embedder.available():
        return [], {}

    qvec = embedder.encode(question)
    if qvec is None or qvec.size == 0:
        return [], {}

    chunks = db.query(Chunk).filter(Chunk.embedding_json.isnot(None)).all()
    if not chunks:
        return [], {}

    vectors = []
    meta = []
    for c in chunks:
        try:
            v = np.asarray(json.loads(c.embedding_json), dtype=np.float32)
        except Exception:
            continue
        if v.size == embedder.dimension:
            vectors.append(v)
            meta.append(c)

    if not vectors:
        return [], {}

    matrix = np.vstack(vectors)
    sims = cosine_similarity(qvec, matrix)  # 1-D array, already cosine (normalized)

    # Best semantic score per section (a section may own several chunks).
    sec_scores: Dict[int, float] = {}
    for sim, c in zip(sims, meta):
        sid = c.section_id
        val = float(sim)
        if sid not in sec_scores or val > sec_scores[sid]:
            sec_scores[sid] = val

    if not sec_scores:
        return [], {}

    ranked = sorted(sec_scores.items(), key=lambda x: x[1], reverse=True)[:top_k]
    sec_ids = [sid for sid, _ in ranked]
    sec_by_id = {s.id: s for s in db.query(Section).filter(Section.id.in_(sec_ids)).all()}
    ordered = [sec_by_id[sid] for sid, _ in ranked if sid in sec_by_id]
    return ordered, {sid: sc for sid, sc in ranked}


def hybrid_retrieve(
    db: Session,
    question: str,
    top_k: int = 5,
    semantic: bool = True,
) -> Tuple[List[RetrievedSection], Dict[str, object]]:
    """Run keyword + (optional) semantic retrieval and fuse with RRF.

    Returns (ranked_sections, info) where info reports the active mode and
    counts for transparency in the API response.
    """
    kw_list, kw_scores = bm25_retrieve(db, question, top_k=top_k * 2)

    info: Dict[str, object] = {
        "keyword_count": len(kw_list),
        "semantic_enabled": False,
        "semantic_count": 0,
    }

    sem_list: List[Section] = []
    sem_scores: Dict[int, float] = {}
    if semantic:
        sem_list, sem_scores = semantic_retrieve(db, question, top_k=top_k * 2)
        info["semantic_enabled"] = True
        info["semantic_count"] = len(sem_list)

    # Reciprocal Rank Fusion across the two ranked lists.
    fused: Dict[int, Dict[str, object]] = {}
    for rank, sec in enumerate(kw_list):
        entry = fused.setdefault(sec.id, {"kw": 0.0, "sem": 0.0, "sec": sec})
        entry["kw"] += 1.0 / (_RRF_K + rank + 1)
    for rank, sec in enumerate(sem_list):
        entry = fused.setdefault(sec.id, {"kw": 0.0, "sem": 0.0, "sec": sec})
        entry["sem"] += 1.0 / (_RRF_K + rank + 1)
        entry["sec"] = sec  # prefer the section object from whichever list

    ranked = sorted(fused.values(), key=lambda d: (d["kw"] + d["sem"]), reverse=True)

    results: List[RetrievedSection] = []
    for d in ranked[:top_k]:
        sec = d["sec"]
        kw = d["kw"]
        sm = d["sem"]
        if kw > 0 and sm > 0:
            method = "hybrid"
        elif sm > 0:
            method = "semantic"
        else:
            method = "keyword"
        results.append(
            RetrievedSection(
                section=sec,
                score=float(kw + sm),
                method=method,
                keyword_score=kw_scores.get(sec.id, 0.0),
                semantic_score=sem_scores.get(sec.id, 0.0),
            )
        )

    info["mode"] = "hybrid" if (sem_list and kw_list) else ("keyword-only" if kw_list else "none")
    return results, info
