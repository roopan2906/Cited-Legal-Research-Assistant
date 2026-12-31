# Cited Legal Research Assistant

An AI-powered legal research assistant for **Indian IT and Data Protection Law** built for law-firm associates.

## Target Legal Corpus
- Information Technology Act, 2000 (IT Act)
- Digital Personal Data Protection Act, 2023 (DPDP Act)
- Related Indian IT and data protection rules (e.g., IT (Intermediary Guidelines and Digital Media Ethics Code) Rules, 2021; IT (Reasonable Security Practices and Procedures and Sensitive Personal Data or Information) Rules, 2011)

> **Note:** No fabricated legal text is bundled in this repository. The
> official Act/Rule files were **not provided**, so the repo ships with
> clearly-labelled **synthetic** sample files (`data/raw/SYNTHETIC_*.txt`)
> that demonstrate the pipeline. Place the real official PDF/TXT copies in
> `data/raw/` before running ingestion. The ingestion pipeline is ready for
> them.

## Tech Stack
- **Backend:** Python 3.11+, FastAPI, SQLAlchemy, SQLite
- **Retrieval:** BM25 (keyword) + local sentence-transformers embeddings (semantic), fused with Reciprocal Rank Fusion (RRF)
- **Embeddings:** `sentence-transformers/all-MiniLM-L6-v2` (local, no paid API); automatic offline lexical fallback when the model cannot be downloaded
- **Frontend:** React (Vite), served by nginx in the containerised deployment
- **LLM:** Google Gemini API (optional; extractive fallback when no API key is configured)
- **Auth:** Optional token-based authentication (disabled by default; enabled via `.env`)
- **Deployment:** Docker + Docker Compose, plus a shell one-command installer
- **Testing:** Pytest (147 tests)

## Project Structure
```
Cited-Legal-Research-Assistant/
├── backend/
│   ├── requirements.txt
│   └── app/
│       ├── main.py         # FastAPI endpoints
│       ├── config.py       # Env configuration (incl. embedding + chunking)
│       ├── database.py     # SQLite engine & session
│       ├── models.py       # Document, Section, Chunk (+embedding), Thread, Answer, pinned_sections
│       ├── schemas.py      # Request/response schemas (retrieval_mode, closest_sections, threads, eval)
│           ├── parser.py       # Legal section parser + section-aware overlapping chunker
│           ├── ingest.py       # Corpus ingestion + embedding storage
│           ├── embeddings.py   # Local embedding engine (MiniLM or offline fallback)
│           ├── retrieval.py    # BM25 + semantic + RRF hybrid retrieval
│           ├── citation.py     # Citation formatting & verification
│           ├── qa.py           # Hybrid Q&A pipeline with verified citations & refusal
│           ├── library.py      # Document library: upload, detail, section tree, search
│           ├── threads.py      # Research threads + pinned sections
│           ├── export.py       # Printable research-note (HTML) export
│           ├── evaluation.py   # 40-question evaluation framework (Day 4 metrics)
│           └── auth.py         # Optional token-based authentication
├── data/
│   ├── raw/                # Place official legal documents (.txt / .pdf) here
│   └── eval_questions.json # Bundled 40-question synthetic evaluation dataset
├── frontend/
│   ├── Dockerfile          # Frontend build + nginx serving
│   ├── nginx.conf          # Serves SPA + proxies /api to backend
│   ├── package.json
│   ├── vite.config.js
│   └── src/
│       ├── App.jsx         # Multi-view app shell with sidebar navigation
│       ├── api.js          # API client helper
│       ├── index.css
│       └── components/
│           ├── Dashboard.jsx
│           ├── DocumentLibrary.jsx
│           ├── ResearchAssistant.jsx
│           ├── ResearchThreads.jsx
│           ├── Evaluation.jsx
│           ├── SectionModal.jsx
│           └── CitationCard.jsx
├── tests/
│   ├── conftest.py         # Synthetic fixtures + test database
│   ├── test_parser.py      # Day 1 parser tests
│   ├── test_embeddings.py  # Embedding engine + offline fallback
│   ├── test_retrieval.py   # Keyword, semantic, hybrid RRF
│   ├── test_chunking.py    # Section-aware + overlapping chunks
│   ├── test_citation.py    # Citation verification & rejection
│   ├── test_qa.py          # Evidence-based refusal + citations
│   ├── test_api.py         # API integration
│   ├── test_library.py     # Document upload, section tree, search
│   ├── test_threads.py     # Research threads + pinning
│   ├── test_export_evaluation.py # Export + evaluation framework
│   ├── test_parser_day4.py         # TXT/MD/HTML/PDF + malformed parser tests
│   ├── test_citation_refusal_day4.py # Citation + refusal behaviour tests
│   ├── test_auth_day4.py           # Login, tokens, protected endpoints
│   ├── test_validation_day4.py     # Input validation + injection safety
│   └── test_integration_day4.py    # End-to-end flows
├── backend/Dockerfile      # Backend container image
├── docker-compose.yml      # One-command deployment
├── setup.sh                # One-command local install
├── start.sh                # Start backend + frontend
├── .env.example
└── .gitignore
```

## Quick Start (Day 4)

### Option A — One command (Docker Compose)
```bash
docker compose up --build
```
Then open **http://localhost:8080**. The backend is on `:8000` (proxied
through nginx), the SQLite DB and raw documents persist in a Docker volume,
and a health check is configured. Auth is off by default, so it runs with
zero configuration.

### Option B — One command (shell installer, no Docker)
```bash
./setup.sh && ./start.sh
```
`setup.sh` creates a virtual environment, installs all dependencies, ingests
the sample corpus and installs frontend dependencies. `start.sh` launches the
backend (`:8000`) and frontend (`:5173`). Frontend: **http://localhost:5173**.

### Option C — Manual setup
Follow the steps below for full control.

### 1. Backend Setup
```bash
python3 -m venv .venv
source .venv/bin/activate   # On Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
cp .env.example .env        # Add your GEMINI_API_KEY (optional)
```

### 2. Embedding Model Setup
The app uses the local model `sentence-transformers/all-MiniLM-L6-v2`. On
first run it is downloaded from Hugging Face (requires internet). If it
cannot be downloaded (e.g. offline environment), the system automatically
falls back to a deterministic offline **lexical** embedder so hybrid
retrieval still works — the active engine is reported via `/api/health` and
each `/api/ask` response as `embedding_status` (`minilm` or
`lexical-fallback`).

To pre-download the model:
```bash
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"
```

### 3. Add Legal Documents & Ingest
Place official `.txt` / `.md` / `.pdf` files in `data/raw/` (see
`data/raw/README.md`), then run:
```bash
python3 -m backend.app.ingest
```
This parses each document into sections, chunks each section (sentence-aware
+ overlapping), generates local embeddings, and stores everything in SQLite.
The synthetic sample files included are fictional and are safe to ingest for
a demo.

### 4. Run Backend Server
```bash
uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000
```

### 5. Run Frontend Server
```bash
cd frontend
npm install
npm run dev
```

### 6. Run Tests
```bash
pytest
```
All tests use synthetic fixtures and require **no live Gemini API key and no
internet access** (the embedding engine falls back automatically).

## API
| Method | Endpoint | Description |
| --- | --- | --- |
| GET | `/api/health` | Corpus + embedding engine status (public) |
| POST | `/api/login` | Obtain an auth token (when auth is enabled) |
| GET | `/api/auth/status` | Report whether auth is currently required |
| GET | `/api/dashboard` | Day 3 overview counts (docs, sections, threads, answers, pinned) |
| GET | `/api/documents` | Ingested legal documents |
| GET | `/api/documents/{id}` | Document detail with section tree |
| GET | `/api/documents/search?q=` | Search documents and sections |
| POST | `/api/documents/upload` | Upload & ingest a document (multipart) |
| GET | `/api/sections/{id}` | A single section's full original text |
| POST | `/api/ask` | Cited Q&A (hybrid retrieval, verified citations, refusal) |
| GET | `/api/threads` | List research threads |
| POST | `/api/threads` | Create a research thread |
| GET | `/api/threads/{id}` | Thread with answers + pinned sections |
| PATCH | `/api/threads/{id}` | Update a thread title |
| POST | `/api/threads/{id}/ask` | Ask a question within a thread |
| POST | `/api/threads/{id}/pin` | Pin a section to a thread |
| POST | `/api/threads/{id}/unpin` | Unpin a section from a thread |
| GET | `/api/threads/{id}/pinned` | List a thread's pinned sections |
| GET | `/api/threads/{id}/export` | Printable HTML research note |
| GET | `/api/evaluation/questions` | Bundled 40-question dataset |
| POST | `/api/evaluation/run` | Run the evaluation and return metrics |

`POST /api/ask` response includes: `answer`, `refused`, `citations`
(verified only), `retrieval_mode` (`hybrid` / `keyword-only` / `none`),
`embedding_status`, `closest_sections` (surfaced on refusal), `mode`,
`thread_id`, `answer_id`.

## Day 2 Features
- **Hybrid retrieval** — BM25 keyword ranking + local sentence-transformers
  semantic similarity, fused with Reciprocal Rank Fusion (RRF). Duplicate
  sections are removed and source metadata is preserved throughout.
- **Section-level chunking** — sentence-aware overlapping chunks; chunks never
  cross section boundaries; long sections are split on sentence boundaries
  with overlap for context. Every chunk keeps document name, type,
  section/rule number, heading, subsection info, original text, index and IDs.
- **Local embeddings** — `all-MiniLM-L6-v2` with cosine similarity; no paid
  embedding API. Graceful offline lexical fallback when the model cannot be
  downloaded, with a clear status.
- **Citation formatting & verification** — consistent `[Source: <doc> – Section X]`
  format; every citation is verified against the database; invented or
  nonexistent citations are rejected and never shown as verified;
  duplicates are removed.
- **Evidence-based refusal** — refuses to answer when the corpus lacks
  supporting evidence, and returns the closest matching sections (with
  scores) for transparency. Verified answers, insufficient-evidence refusals,
  and no-match refusals are clearly distinguished.
- **Updated frontend** — retrieval mode badge, embedding status, verified
  citation cards, refusal indicator and closest-matching-sections view,
  loading/error states.

## Day 3 Features
- **Document library** — upload PDF/TXT/Markdown/HTML legal documents;
  validation of file type and size (25 MB cap); safe filename handling; the
  uploaded file is stored and ingested through the **existing** pipeline
  (parser → section-aware chunking → embeddings → SQLite), so there is no
  duplicate document-processing logic. Ingestion status and meaningful parse
  errors are surfaced.
- **Section tree** — each document's extracted sections/rules are browsable
  as an expandable/collapsible tree; clicking a section opens the full
  original legal text in a modal. The library supports title/section search
  and shows document + section counts.
- **Research threads** — create named research matters, ask questions inside
  a thread, and review saved question/answer history. Pin important legal
  sections to a thread and unpin them; pinned sections are stored via a
  separate `pinned_sections` association table (thread↔section) so deleting
  or updating a thread does not corrupt unrelated records, and cross-thread
  data mixing is prevented.
- **Printable research notes** — export any research thread as a clean,
  browser-printable HTML report (project title, thread title, export date,
  questions, answers, verified citations, pinned sections, document
  references). Refusal status is preserved. Print the HTML to PDF from the
  browser for paginated output.
- **Evaluation screen** — a bundled, clearly-labelled **synthetic** 40-question
  dataset (`data/eval_questions.json`) is run through the existing retrieval +
  Q&A pipeline. It computes **citation accuracy**
  (valid cited refs / total cited refs × 100) and **expected-section coverage**
  as a separate metric, then displays per-question results (expected vs
  retrieved sections, valid/invalid citations, failures) and a summary. The
  framework is ready to evaluate real documents once ingested — the synthetic
  results must not be claimed as real legal citation accuracy.
- **Dashboard & navigation** — a sidebar-driven UI with Dashboard, Document
  Library, Research Assistant, Research Threads, and Evaluation views.
  Dashboard shows total documents, sections, threads, answers, pinned
  sections, and retrieval status. Professional, responsive, with loading,
  empty and error states.

## Day 4 Features
- **One-command install** — two deployment paths: Docker Compose (`docker
  compose up --build` → http://localhost:8080) and a shell installer
  (`./setup.sh && ./start.sh`). Both install dependencies, ingest the corpus,
  initialise SQLite and start frontend + backend, with a `/api/health`
  health-check. Missing dependencies/config are handled with clear messages;
  no secrets are committed (auth is off by default).
- **Login & auth** — optional token-based authentication. When
  `AUTH_REQUIRED=true`, `POST /api/login` returns a token used as a
  `Authorization: Bearer <token>` header on protected endpoints
  (documents, search, upload, sections, ask, threads, evaluation). Generic
  401s with no information leak; `/api/health` and `/api/login` stay public.
- **Reliability** — structured logging, HTTP request logging, and uniform
  error responses (422 validation, 404/401 HTTP, generic 500) with no stack
  traces, API keys or passwords exposed. Input sanitisation, file-upload
  security and DB connection handling applied across the API.
- **Complete evaluation** — the 40-question framework now reports
  `processed`, `failed`, `refused`, `refusal_rate`, `citation_accuracy`,
  `expected_section_coverage`, `valid_citations`, `invalid_citations`,
  per-question results, `metrics_explanation`, and an explicit
  `is_synthetic_fixture` flag with a disclaimer. Re-run button, loading and
  success/failure states. Synthetic results are clearly labelled and must not
  be claimed as real Indian legal citation accuracy.
- **Parser hardening** — HTML/`.htm` support (tags stripped, block structure
  preserved), Markdown and HTML-heading tolerant section matching, and
  robust handling of empty/invalid/malformed documents.
- **Expanded test suite** — 147 tests covering parser formats, citation
  verification & refusal, login/auth/tokens, input validation & injection
  safety, and end-to-end flows. All tests verify real behaviour and run offline.

## Configuration (`.env`)
| Variable | Default | Purpose |
| --- | --- | --- |
| `GEMINI_API_KEY` | — | Gemini key (optional) |
| `GEMINI_MODEL` | `gemini-2.0-flash` | Gemini model |
| `DATABASE_URL` | `sqlite:///./legal_assistant.db` | SQLite URL |
| `CORS_ORIGINS` | `http://localhost:5173,...` | Comma-separated allowed origins |
| `RAW_DATA_DIR` | `data/raw` | Ingestion source directory |
| `EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Local embedding model |
| `CHUNK_MAX_CHARS` | `1200` | Max characters per chunk |
| `CHUNK_OVERLAP` | `150` | Overlap characters between chunks |
| `AUTH_REQUIRED` | `false` | Enable token auth on protected endpoints |
| `AUTH_USERNAME` | — | Username for `/api/login` (when auth enabled) |
| `AUTH_PASSWORD` | — | Password for `/api/login` (when auth enabled) |
| `AUTH_TOKEN` | — | Bearer token accepted on protected endpoints |

## 5-Day Roadmap
- **Day 1:** Project setup, legal section parser, data model, basic cited Q&A thin slice, GitHub push.
- **Day 2:** Hybrid retrieval (BM25 + local embeddings + RRF), section-level chunking, strict citation verification & evidence-based refusal with closest sections. ✅
- **Day 3:** Document library & section tree, document upload/ingestion, research threads with pinned sections, printable research-note export, and a 40-question evaluation framework with citation accuracy. ✅
- **Day 4:** Docker Compose / one-command setup, login & token auth, reliability & error handling, complete evaluation metrics, parser hardening, expanded test suite. ✅
- **Day 5:** Manual verification of 20 answers, fixes, CHANGELOG, release ZIP, clean-env test, demo video.
