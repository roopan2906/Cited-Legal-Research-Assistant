"""Pydantic request/response schemas for the API (Day 1 + Day 2 + Day 3)."""

from typing import List, Optional

from pydantic import BaseModel, Field


class CitationOut(BaseModel):
    section_id: int
    document_title: str
    doc_type: str
    section_number: str
    citation_label: str
    heading: str
    excerpt: str


class RetrievedSectionOut(BaseModel):
    """A section surfaced by retrieval (used for 'closest sections' on refusal)."""

    section_id: int
    document_title: str
    doc_type: str
    section_number: str
    citation_label: str
    heading: str
    excerpt: str
    score: float
    method: str  # "hybrid" | "keyword" | "semantic"


class AskRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=2000)
    thread_id: Optional[int] = None


class AskResponse(BaseModel):
    thread_id: int
    answer_id: int
    question: str
    answer: str
    refused: bool
    citations: List[CitationOut]
    mode: str  # "gemini" | "local-extractive" | "refusal"
    retrieval_mode: str  # "hybrid" | "keyword-only" | "none"
    embedding_status: str  # "minilm" | "lexical-fallback" | "unavailable"
    closest_sections: List[RetrievedSectionOut] = []


class DocumentOut(BaseModel):
    id: int
    slug: str
    title: str
    doc_type: str
    source_file: str
    section_count: int


class HealthOut(BaseModel):
    status: str
    documents: int
    sections: int
    chunks: int
    gemini_configured: bool
    embedding_status: str
    semantic_enabled: bool


# ---- Day 3: Document library ----

class SectionOut(BaseModel):
    id: int
    document_id: int
    section_number: str
    heading: str
    citation_label: str
    order_index: int
    excerpt: str


class DocumentDetailOut(BaseModel):
    id: int
    slug: str
    title: str
    doc_type: str
    source_file: str
    section_count: int
    sections: List[SectionOut]


class DocumentSearchResult(BaseModel):
    document: DocumentOut
    matched_sections: List[SectionOut]


# ---- Day 3: Research threads ----

class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=255)
    password: str = Field(..., min_length=1, max_length=255)


class ThreadCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)


class ThreadUpdate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)


class ThreadOut(BaseModel):
    id: int
    title: str
    created_at: str
    updated_at: str
    answer_count: int
    pinned_count: int


class ThreadDetailOut(BaseModel):
    id: int
    title: str
    created_at: str
    updated_at: str
    answers: List[dict]
    pinned_sections: List[CitationOut]


class PinRequest(BaseModel):
    section_id: int


# ---- Day 3: Dashboard ----

class DashboardOut(BaseModel):
    documents: int
    sections: int
    chunks: int
    threads: int
    answers: int
    pinned: int
    embedding_status: str
    semantic_enabled: bool
    gemini_configured: bool


# ---- Day 3: Evaluation ----

class EvalQuestionOut(BaseModel):
    id: int
    question: str
    expected_document: str
    expected_section: str
    expected_source_id: Optional[int] = None
    notes: str = ""


class EvalQuestionResult(BaseModel):
    id: int
    question: str
    expected_document: str
    expected_section: str
    expected_found: bool
    refused: bool = False
    cited_sections: List[str]
    valid_citations: int
    invalid_citations: int
    correct: bool
    error: Optional[str] = None


class EvalSummary(BaseModel):
    total_questions: int
    processed: int
    failed: int = 0
    refused: int = 0
    refusal_rate: float = 0.0
    valid_citations: int
    invalid_citations: int
    missing_expected: int
    citation_accuracy: float
    expected_section_coverage: float
    results: List[EvalQuestionResult]
    timestamp: str
    metrics_explanation: dict = {}
    is_synthetic_fixture: bool = True
    disclaimer: str = ""
