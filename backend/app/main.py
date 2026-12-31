"""
FastAPI application: cited legal research assistant API (Day 1 + Day 2 + Day 3).

Endpoints:
  GET  /api/health                      -> backend + corpus + embedding status
  GET  /api/dashboard                   -> Day 3 overview counts
  GET  /api/documents                   -> ingested legal documents
  GET  /api/documents/{document_id}     -> document detail with section tree
  GET  /api/documents/search            -> search documents & sections
  POST /api/documents/upload            -> upload & ingest a document
  GET  /api/sections/{section_id}       -> a single section's full text
  POST /api/ask                         -> cited question answering (hybrid retrieval)
  GET  /api/threads                     -> list research threads
  POST /api/threads                     -> create a research thread
  GET  /api/threads/{thread_id}         -> a thread with answers + pinned sections
  PATCH /api/threads/{thread_id}        -> update a thread title
  POST /api/threads/{thread_id}/ask     -> ask a question in a thread
  POST /api/threads/{thread_id}/pin     -> pin a section to a thread
  POST /api/threads/{thread_id}/unpin   -> unpin a section from a thread
  GET  /api/threads/{thread_id}/pinned  -> list pinned sections
  GET  /api/threads/{thread_id}/export  -> printable HTML research note
  GET  /api/evaluation/questions        -> bundled 40-question dataset
  POST /api/evaluation/run              -> run the evaluation
"""

import json
import logging

from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.auth import auth_enabled, login, require_auth
from backend.app.config import settings
from backend.app.database import Base, engine, get_db
from backend.app.embeddings import get_embedder
from backend.app.evaluation import load_eval_dataset, run_evaluation
from backend.app.export import export_thread_html
from backend.app.library import (
    UploadError,
    get_document_detail,
    get_section,
    search_documents,
    upload_document,
)
from backend.app.models import Answer, Chunk, Document, Section, Thread
from backend.app.qa import answer_question
from backend.app.schemas import (
    AskRequest,
    AskResponse,
    CitationOut,
    DashboardOut,
    DocumentOut,
    DocumentSearchResult,
    EvalQuestionOut,
    EvalSummary,
    HealthOut,
    LoginRequest,
    PinRequest,
    RetrievedSectionOut,
    SectionOut,
    ThreadCreate,
    ThreadDetailOut,
    ThreadOut,
    ThreadUpdate,
)
from backend.app.threads import (
    ask_in_thread,
    create_thread,
    get_thread_detail,
    list_pinned_sections,
    list_threads,
    pin_section,
    unpin_section,
    update_thread_title,
)

# Structured application logging. Never log request bodies that may contain
# sensitive data; log only method, path and status for observability.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("legal_assistant")

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Cited Legal Research Assistant API",
    description="Cited Q&A for Indian IT and Data Protection Law (hybrid retrieval + verified citations + research library & threads).",
    version="0.4.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        # Return a generic 500 without leaking stack traces or internals.
        return JSONResponse(
            status_code=500,
            content={"detail": "An internal error occurred. Please try again later."},
        )
    logger.info("%s %s -> %s", request.method, request.url.path, response.status_code)
    return response


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    # Return a clean 422 without echoing internal validation internals.
    return JSONResponse(
        status_code=422,
        content={"detail": "Invalid request. Please check your input."},
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(SQLAlchemyError)
async def db_exception_handler(request: Request, exc: SQLAlchemyError):
    logger.exception("Database error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "A database error occurred. Please try again later."},
    )


def _gemini_ready() -> bool:
    return bool(settings.GEMINI_API_KEY) and settings.GEMINI_API_KEY != "your_gemini_api_key_here"


def _parse_citations(raw_json) -> list[CitationOut]:
    return [CitationOut(**c) for c in json.loads(raw_json or "[]")]


@app.get("/api/health", response_model=HealthOut)
def health_check(db: Session = Depends(get_db)):
    embedder = get_embedder()
    return HealthOut(
        status="ok",
        documents=db.query(Document).count(),
        sections=db.query(Section).count(),
        chunks=db.query(Chunk).count(),
        gemini_configured=_gemini_ready(),
        embedding_status=embedder.status,
        semantic_enabled=embedder.available(),
    )


@app.post("/api/login")
def login_endpoint(payload: LoginRequest, db: Session = Depends(get_db)):
    """Exchange credentials for a bearer token (when auth is configured).

    Returns a generic 401 for invalid credentials without revealing whether
    the username or password was wrong.
    """
    token = login(db, payload.username, payload.password)
    if token is None:
        raise HTTPException(
            status_code=401, detail="Invalid username or password"
        )
    return {"token": token, "token_type": "bearer", "auth_required": auth_enabled()}


@app.get("/api/auth/status")
def auth_status():
    """Report whether authentication is currently required (public)."""
    return {"auth_required": auth_enabled()}


@app.get("/api/dashboard", response_model=DashboardOut)
def dashboard(db: Session = Depends(get_db)):
    embedder = get_embedder()
    pinned_count = (
        db.query(Thread)
        .join(Thread.pinned_sections)
        .count()
    )
    return DashboardOut(
        documents=db.query(Document).count(),
        sections=db.query(Section).count(),
        chunks=db.query(Chunk).count(),
        threads=db.query(Thread).count(),
        answers=db.query(Answer).count(),
        pinned=pinned_count,
        embedding_status=embedder.status,
        semantic_enabled=embedder.available(),
        gemini_configured=_gemini_ready(),
    )


@app.get("/api/documents", response_model=list[DocumentOut])
def list_documents(db: Session = Depends(get_db), _auth: str = Depends(require_auth)):
    docs = db.query(Document).order_by(Document.title.asc()).all()
    return [
        DocumentOut(
            id=d.id,
            slug=d.slug,
            title=d.title,
            doc_type=d.doc_type,
            source_file=d.source_file,
            section_count=len(d.sections),
        )
        for d in docs
    ]


@app.get("/api/documents/search", response_model=list[DocumentSearchResult])
def search_documents_endpoint(q: str = "", db: Session = Depends(get_db), _auth: str = Depends(require_auth)):
    results = search_documents(db, q)
    return [
        DocumentSearchResult(
            document=DocumentOut(**r["document"]),
            matched_sections=[SectionOut(**s) for s in r["matched_sections"]],
        )
        for r in results
    ]


@app.get("/api/documents/{document_id}", response_model=dict)
def document_detail(document_id: int, db: Session = Depends(get_db), _auth: str = Depends(require_auth)):
    detail = get_document_detail(db, document_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return detail


@app.post("/api/documents/upload")
def upload_document_endpoint(file: UploadFile = File(...), db: Session = Depends(get_db), _auth: str = Depends(require_auth)):
    raw = file.file.read()
    try:
        result = upload_document(db, raw, file.filename or "untitled")
    except UploadError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return result


@app.get("/api/sections/{section_id}", response_model=dict)
def section_detail(section_id: int, db: Session = Depends(get_db), _auth: str = Depends(require_auth)):
    sec = get_section(db, section_id)
    if sec is None:
        raise HTTPException(status_code=404, detail="Section not found")
    return sec


@app.post("/api/ask", response_model=AskResponse)
def ask(payload: AskRequest, db: Session = Depends(get_db), _auth: str = Depends(require_auth)):
    ans: Answer = answer_question(db, payload.question.strip(), thread_id=payload.thread_id)

    citations = _parse_citations(ans.citations_json)
    closest = [RetrievedSectionOut(**c) for c in getattr(ans, "_closest", [])]
    mode = "refusal" if ans.refused else getattr(ans, "_mode", "local-extractive")
    return AskResponse(
        thread_id=ans.thread_id,
        answer_id=ans.id,
        question=ans.question,
        answer=ans.answer_text,
        refused=ans.refused,
        citations=citations,
        mode=mode,
        retrieval_mode=getattr(ans, "_retrieval_mode", "keyword-only"),
        embedding_status=getattr(ans, "_embedding_status", "unavailable"),
        closest_sections=closest,
    )


@app.get("/api/threads", response_model=list[ThreadOut])
def threads_list(db: Session = Depends(get_db), _auth: str = Depends(require_auth)):
    return list_threads(db)


@app.post("/api/threads", response_model=ThreadOut)
def threads_create(payload: ThreadCreate, db: Session = Depends(get_db), _auth: str = Depends(require_auth)):
    thread = create_thread(db, payload.title)
    return ThreadOut(
        id=thread.id,
        title=thread.title,
        created_at=thread.created_at.isoformat(),
        updated_at=thread.updated_at.isoformat(),
        answer_count=0,
        pinned_count=0,
    )


@app.get("/api/threads/{thread_id}", response_model=ThreadDetailOut)
def thread_get(thread_id: int, db: Session = Depends(get_db), _auth: str = Depends(require_auth)):
    detail = get_thread_detail(db, thread_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Thread not found")
    return ThreadDetailOut(
        id=detail["id"],
        title=detail["title"],
        created_at=detail["created_at"],
        updated_at=detail["updated_at"],
        answers=detail["answers"],
        pinned_sections=[CitationOut(**c) for c in detail["pinned_sections"]],
    )


@app.patch("/api/threads/{thread_id}", response_model=ThreadOut)
def thread_update(thread_id: int, payload: ThreadUpdate, db: Session = Depends(get_db), _auth: str = Depends(require_auth)):
    thread = update_thread_title(db, thread_id, payload.title)
    if thread is None:
        raise HTTPException(status_code=404, detail="Thread not found")
    return ThreadOut(
        id=thread.id,
        title=thread.title,
        created_at=thread.created_at.isoformat(),
        updated_at=thread.updated_at.isoformat(),
        answer_count=db.query(Answer).filter(Answer.thread_id == thread.id).count(),
        pinned_count=len(thread.pinned_sections),
    )


@app.post("/api/threads/{thread_id}/ask", response_model=AskResponse)
def thread_ask(thread_id: int, payload: AskRequest, db: Session = Depends(get_db), _auth: str = Depends(require_auth)):
    ans = ask_in_thread(db, thread_id, payload.question.strip())
    if ans is None:
        raise HTTPException(status_code=404, detail="Thread not found")
    citations = _parse_citations(ans.citations_json)
    closest = [RetrievedSectionOut(**c) for c in getattr(ans, "_closest", [])]
    mode = "refusal" if ans.refused else getattr(ans, "_mode", "local-extractive")
    return AskResponse(
        thread_id=ans.thread_id,
        answer_id=ans.id,
        question=ans.question,
        answer=ans.answer_text,
        refused=ans.refused,
        citations=citations,
        mode=mode,
        retrieval_mode=getattr(ans, "_retrieval_mode", "keyword-only"),
        embedding_status=getattr(ans, "_embedding_status", "unavailable"),
        closest_sections=closest,
    )


@app.post("/api/threads/{thread_id}/pin", response_model=ThreadOut)
def thread_pin(thread_id: int, payload: PinRequest, db: Session = Depends(get_db), _auth: str = Depends(require_auth)):
    thread = pin_section(db, thread_id, payload.section_id)
    if thread is None:
        raise HTTPException(status_code=404, detail="Thread or section not found")
    return ThreadOut(
        id=thread.id,
        title=thread.title,
        created_at=thread.created_at.isoformat(),
        updated_at=thread.updated_at.isoformat(),
        answer_count=db.query(Answer).filter(Answer.thread_id == thread.id).count(),
        pinned_count=len(thread.pinned_sections),
    )


@app.post("/api/threads/{thread_id}/unpin", response_model=ThreadOut)
def thread_unpin(thread_id: int, payload: PinRequest, db: Session = Depends(get_db), _auth: str = Depends(require_auth)):
    thread = unpin_section(db, thread_id, payload.section_id)
    if thread is None:
        raise HTTPException(status_code=404, detail="Thread not found")
    return ThreadOut(
        id=thread.id,
        title=thread.title,
        created_at=thread.created_at.isoformat(),
        updated_at=thread.updated_at.isoformat(),
        answer_count=db.query(Answer).filter(Answer.thread_id == thread.id).count(),
        pinned_count=len(thread.pinned_sections),
    )


@app.get("/api/threads/{thread_id}/pinned", response_model=list[CitationOut])
def thread_pinned(thread_id: int, db: Session = Depends(get_db), _auth: str = Depends(require_auth)):
    pinned = list_pinned_sections(db, thread_id)
    if pinned is None:
        raise HTTPException(status_code=404, detail="Thread not found")
    return [CitationOut(**c) for c in pinned]


@app.get("/api/threads/{thread_id}/export", response_class=HTMLResponse)
def thread_export(thread_id: int, db: Session = Depends(get_db), _auth: str = Depends(require_auth)):
    html_note = export_thread_html(db, thread_id)
    if html_note is None:
        raise HTTPException(status_code=404, detail="Thread not found")
    return HTMLResponse(html_note)


@app.get("/api/evaluation/questions", response_model=list[EvalQuestionOut])
def evaluation_questions(_auth: str = Depends(require_auth)):
    return [
        EvalQuestionOut(
            id=q["id"],
            question=q["question"],
            expected_document=q.get("expected_document", ""),
            expected_section=q.get("expected_section", ""),
            expected_source_id=q.get("expected_source_id"),
            notes=q.get("notes", ""),
        )
        for q in load_eval_dataset()
    ]


@app.post("/api/evaluation/run", response_model=EvalSummary)
def evaluation_run(db: Session = Depends(get_db), _auth: str = Depends(require_auth)):
    return run_evaluation(db)
