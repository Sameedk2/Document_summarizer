# AI Document Summarizer – Backend

A production-minded FastAPI backend that accepts PDF, DOCX, TXT and Markdown
documents, extracts their text, and produces **structured, schema-validated
summaries** using xAI's Grok models, with page-level source references.

It is built as the foundation of a small SaaS: modular, testable, secure by
default, and structured so that authentication, PostgreSQL, Redis, background
workers and RAG-style Q&A can be added without rewrites.

---

## Features

- Upload PDF / DOCX / TXT / Markdown with strict validation (extension, declared MIME,
  magic bytes, size, empty/corrupt files, zip-bomb guard)
- Per-format text extraction into one normalised representation (PDF page boundaries preserved)
- Configurable sentence-aware chunking with overlap and page metadata
- Map-reduce summarisation for long documents; single call for short ones
- Structured output (title, overview, executive summary, key points, topics, action items,
  keywords, caveats, source references) validated with Pydantic, with automatic repair retries
- Hallucination mitigations (see [AI summarisation strategy](#ai-summarization-strategy))
- Provider-agnostic LLM interface; xAI isolated in one adapter
- Centralised, consistent error envelope; no stack traces or secrets in responses
- Structured JSON logs with request IDs; no document content or secrets in logs
- Per-client rate limiting behind a swappable interface
- OpenAPI docs at `/docs` and `/redoc`
- 112 tests; the xAI API is always mocked

## Architecture

```
Client
  │  HTTP
  ▼
RequestContextMiddleware  (request ID, access log, last-resort 500 handler)
  ▼
Routes  (api/routes/*)  ── rate-limit dependency, Pydantic validation
  ▼
DocumentService ── validate → extract → store original → repository
  ▼
SummarizationService ── chunk → map (parallel) → consolidate → reduce → validate
  ▼
LLMProvider (Protocol)  ◄── XAIService ──► xAI /v1/chat/completions
```

Dependencies point one way: routes → services → provider/repositories. Routes contain no
business logic and never call Grok directly. `main.create_app()` is the composition root:
all wiring (settings, repository, storage, LLM provider) happens there, which is also what
lets tests inject a fake LLM.

### Folder structure

```
backend/
├── app/
│   ├── main.py                    # App factory / composition root
│   ├── api/
│   │   ├── dependencies.py        # DI: services, settings, doc-ID parsing, rate limit
│   │   ├── responses.py           # Shared OpenAPI error responses
│   │   └── routes/
│   │       ├── health.py          # GET /health
│   │       ├── documents.py       # upload, get metadata
│   │       └── summarization.py   # summarize, get summary
│   ├── core/
│   │   ├── config.py              # Env-driven Settings (pydantic-settings)
│   │   ├── errors.py              # Exception hierarchy + error handlers
│   │   ├── logging.py             # JSON logging + request-ID context
│   │   ├── middleware.py          # Request context middleware
│   │   ├── rate_limit.py          # RateLimiter protocol + in-memory limiter
│   │   └── security.py            # Filename sanitising, client ID, Principal stub
│   ├── models/
│   │   ├── schemas.py             # API + LLM-output Pydantic models
│   │   └── domain.py              # Internal dataclasses (ExtractedDocument, TextChunk…)
│   ├── services/
│   │   ├── document_service.py    # Upload/get/summarise use-cases
│   │   ├── extraction_service.py  # PDF / DOCX / text extractors
│   │   ├── chunking_service.py    # Sentence-aware overlapping chunker
│   │   ├── summarization_service.py # Strategy, validation, retries, safeguards
│   │   ├── llm_provider.py        # Provider-neutral LLMProvider protocol
│   │   └── xai_service.py         # xAI/Grok adapter (retries, timeouts, errors)
│   ├── repositories/
│   │   ├── document_repository.py # Persistence boundary (in-memory today)
│   │   └── file_storage.py        # Local file storage (UUID-named files)
│   ├── prompts/summarization.py   # All prompt text
│   └── utils/
│       ├── file_validation.py     # Upload validation
│       └── text_processing.py     # Normalisation, sentence split, JSON parsing
├── tests/                         # Pytest suite
├── uploads/                       # Stored originals (git-ignored)
├── Dockerfile  requirements.txt  requirements-dev.txt  pytest.ini  .env.example
```

Deviations from the originally suggested layout, and why: `core/errors.py` (one exception
hierarchy → consistent API errors), `core/middleware.py` and `core/rate_limit.py`
(cross-cutting concerns kept out of routes), `models/domain.py` (internal objects are not API
contracts), `repositories/` (the seam where a database goes), `services/llm_provider.py`
(the interface that keeps xAI replaceable).

## Technology choices

| Choice | Why |
|---|---|
| FastAPI + Pydantic v2 | Typed request/response models, automatic OpenAPI, validation of enums/options without manual string checks |
| `pypdf` | Pure-Python, BSD-licensed, per-page extraction. PyMuPDF is faster and extracts layout better but is AGPL, a problem for commercial SaaS. It can be swapped in behind `DocumentExtractor` |
| `python-docx` | Reads paragraphs, headings and tables in document order |
| `httpx` (no vendor SDK) | xAI is OpenAI-compatible; raw HTTP keeps the provider swappable, gives explicit timeout/retry control, and is trivially mockable with `httpx.MockTransport` |
| Magic-byte sniffing | No native `libmagic` dependency in Docker |
| In-memory repository | MVP needs no DB; the repository interface is the migration seam |

## Installation and local run

Requires Python 3.12+.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                 # then edit .env and set XAI_API_KEY
uvicorn app.main:create_app --factory --reload --port 8000
```

Open <http://localhost:8000/docs> (Swagger UI) or <http://localhost:8000/redoc>.

Without `XAI_API_KEY` the service still starts: health, upload and metadata work, and
`/summarize` returns `503 CONFIGURATION_ERROR`.

### Environment configuration

All settings are environment variables (or `.env`); see `.env.example` for every option.
Important ones:

| Variable | Default | Purpose |
|---|---|---|
| `XAI_API_KEY` | – | xAI API key (**required to summarise**; never committed) |
| `XAI_MODEL` | `grok-4` | Model name; check your xAI account for availability |
| `MAX_UPLOAD_BYTES` | 10 MiB | Upload size limit |
| `CHUNK_SIZE_CHARS` / `CHUNK_OVERLAP_CHARS` | 12000 / 800 | Chunking |
| `SINGLE_PASS_MAX_CHARS` | 40000 | Above this, use map-reduce |
| `MAP_CONCURRENCY` | 4 | Parallel chunk calls |
| `LLM_VALIDATION_RETRIES` | 2 | Re-prompts for malformed AI output |
| `XAI_MAX_RETRIES` | 2 | Retries for 429/5xx/timeouts (exponential backoff) |
| `RATE_LIMIT_*` | 60/min, 10/min summarise | Per-client limits |

## Running the tests

```bash
cd backend
pytest
```

Coverage: extraction (PDF/DOCX/TXT/MD, corrupt, empty), chunking (size, sentence boundaries,
overlap, page metadata, long sentences), file validation (incl. spoofing, zip bombs, path
traversal), schemas, rate limiter, xAI service (success, malformed envelope, 429, 5xx,
timeout, auth, missing key, key never logged), summarisation (single-pass, map-reduce,
consolidation, repair retries, option enforcement, reference sanitising), and API
behaviour (upload, errors, summarise, 429, generic 500). No test calls the real xAI API.

## API

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Liveness |
| POST | `/api/v1/documents/upload` | Upload a document (multipart `file`) |
| GET | `/api/v1/documents/{id}` | Metadata and status |
| POST | `/api/v1/documents/{id}/summarize` | Generate a summary (JSON options optional) |
| GET | `/api/v1/documents/{id}/summary` | Retrieve the stored summary |

Summarisation options: `length` (`short`/`medium`/`detailed`), `style`
(`professional`/`simple`/`technical`/`executive`), `include_key_points`, `include_topics`,
`include_action_items`, `include_source_references`. Unknown fields and invalid values
return `422`.

### Examples

```bash
curl http://localhost:8000/health
# {"status":"healthy","version":"1.0.0"}

curl -F "file=@report.pdf;type=application/pdf" http://localhost:8000/api/v1/documents/upload
# {"document_id":"3f2b…","filename":"report.pdf","file_type":"pdf","size_bytes":482133,
#  "page_count":24,"character_count":58211,"status":"uploaded","created_at":"…","last_error_code":null}

curl -X POST http://localhost:8000/api/v1/documents/<ID>/summarize \
  -H "Content-Type: application/json" \
  -d '{"length":"medium","style":"executive","include_action_items":true}'

curl http://localhost:8000/api/v1/documents/<ID>/summary
```

Summary response (abridged):

```json
{
  "document_id": "3f2b…",
  "options": {"length": "medium", "style": "executive", "...": "..."},
  "summary": {
    "title": "FY2025 Annual Report Summary",
    "overview": "…", "executive_summary": "…",
    "key_points": ["Revenue grew 12% year over year."],
    "topics": ["Financial results"], "action_items": [], "keywords": ["revenue"],
    "caveats": ["Segment margins are not disclosed."],
    "source_references": [{"page": 3, "section": "Financial Highlights",
                           "claim": "Revenue grew 12% year over year."}]
  },
  "metadata": {"model": "grok-4", "strategy": "map_reduce", "chunk_count": 5,
               "processing_seconds": 14.2, "usage": {"total_tokens": 23400},
               "warnings": []}
}
```

Errors always look like:

```json
{"error": {"code": "DOCUMENT_TOO_LARGE",
           "message": "The uploaded document exceeds the maximum allowed size.",
           "request_id": "9c1f…"}}
```

Codes include `UNSUPPORTED_FILE_TYPE`, `MIME_TYPE_MISMATCH`, `DOCUMENT_TOO_LARGE`,
`EMPTY_FILE`, `INVALID_FILE_CONTENT`, `CORRUPT_DOCUMENT`, `DOCUMENT_ENCRYPTED`,
`EMPTY_DOCUMENT`, `DOCUMENT_TOO_LONG`, `INVALID_DOCUMENT_ID`, `DOCUMENT_NOT_FOUND`,
`SUMMARY_NOT_FOUND`, `PROCESSING_IN_PROGRESS`, `VALIDATION_ERROR`, `RATE_LIMIT_EXCEEDED`,
`CONFIGURATION_ERROR`, `AI_PROVIDER_ERROR`, `AI_TIMEOUT`, `AI_RATE_LIMITED`,
`AI_RESPONSE_INVALID`, `INTERNAL_ERROR`. Quote the `request_id` when debugging: it appears
on every log line for that request.

## Document-processing pipeline

1. **Validate** (`utils/file_validation.py`): non-empty → size (read capped at limit+1) →
   sanitised filename → extension allow-list → declared MIME (generic `octet-stream` is
   accepted) → content sniffing (`%PDF-`; ZIP with `word/document.xml` and an uncompressed-size
   cap; UTF-8, no NUL bytes for text).
2. **Extract** (`extraction_service.py`): one extractor per type, returning
   `ExtractedDocument(pages, page_count, metadata)`. Text is normalised (newlines, control
   chars, whitespace). Documents with no text (e.g. scanned PDFs) are rejected with
   `EMPTY_DOCUMENT`.
3. **Store**: the original goes to `uploads/<uuid>.<ext>`; metadata and extracted text go to the repository.
4. **Summarise** on demand.

## Chunking strategy

`ChunkingService` splits each page into sentences (regex heuristic), packs sentences into
chunks of about `CHUNK_SIZE_CHARS`, and repeats up to `CHUNK_OVERLAP_CHARS` of trailing
sentences at the start of the next chunk so context is not cut at boundaries. Sentences longer
than a chunk are split on word boundaries. Chunks carry `[Page N]` markers and
`page_start`/`page_end`. Chunk size is a soft target: markers add a few characters. Known limitation: the
sentence splitter is heuristic (abbreviations such as "e.g." can split early).

## AI summarization strategy

- **≤ `SINGLE_PASS_MAX_CHARS`**: one structured call.
- **Larger**: *map*: every chunk → validated `ChunkNotes` (summary, key facts,
  numbers/dates, uncertainties, page-tagged references), run in parallel. *Consolidate*:
  if the notes exceed `MAX_REDUCE_INPUT_CHARS`, adjacent notes are merged in groups,
  repeating up to `MAX_CONSOLIDATION_ROUNDS`. *Reduce*: one final call builds the
  `StructuredSummary` from the notes. Notes are structured (not prose) so figures, dates and
  references survive the intermediate step.
- The strategy is chosen in one method (`SummarizationService.summarize`), so alternatives
  (hierarchical, refine, retrieval-based) can be added without touching callers.

### Hallucination safeguards (and their limits)

1. Strict system prompt: use only the supplied text, never invent facts/figures/pages,
   preserve numbers and dates, separate facts from recommendations, report uncertainty in
   `caveats`.
2. Document text is wrapped in tags and declared untrusted data (mitigates prompt injection
   inside documents).
3. Low temperature (`XAI_TEMPERATURE`, default 0.2) and JSON mode.
4. Pydantic validation of every LLM response; invalid output triggers up to
   `LLM_VALIDATION_RETRIES` re-prompts that include the validation error. Persistent failure
   returns `502 AI_RESPONSE_INVALID` instead of crashing.
5. Source references with page numbers; cited pages that do not exist in the document are
   removed and reported in `metadata.warnings`.
6. Requested options are enforced in code, not just in the prompt.

**These reduce hallucination; they do not eliminate it.** Schema validation checks
*shape*, not *truth*. A model can still produce a plausible but unsupported claim, cite the
wrong (but existing) page, or omit important content. Nothing here verifies that a claim is
actually entailed by the cited text. Treat summaries as aids and verify important claims
against the source. Possible next steps: quote-grounding checks, an LLM/NLI verification
pass, and human review for high-stakes use.

## Security considerations

- Client filename/MIME are never trusted; type is decided by extension **and** content.
- Files are stored as `<uuid>.<ext>`, with a resolved-path check as defence in depth;
  filesystem paths are never returned. Files are written `0600` and never executed.
- Size is limited without buffering oversized bodies; DOCX uncompressed size is capped (zip
  bombs); PDF page count and extracted characters are capped.
- Error responses carry no stack traces, paths, or secrets; validation errors never echo
  submitted values. Stack traces appear only in server logs, only for unexpected 500s.
- Logs never contain the API key, auth headers, or document text.
- API key is a `SecretStr` loaded from the environment; Docker image contains no secrets.
- Request IDs from clients are accepted only if they match a strict pattern.
- `X-Forwarded-For` is ignored unless `TRUST_PROXY_HEADERS=true`.
- Also set a request-body limit at your reverse proxy / load balancer.
- **Not implemented (by design for the MVP)**: authentication, per-user authorisation of
  documents (any caller with a document ID can read it; IDs are unguessable UUIDs, but that is
  not access control), malware scanning.

## Rate limiting

`core/rate_limit.py` defines a `RateLimiter` protocol and an in-memory sliding-window
implementation, applied per client IP via a dependency (stricter on `/summarize`, which costs
money). Limits are per process, so with several workers/replicas each has its own counters.
**Redis upgrade path:** implement `RateLimiter.check()` with a Redis sorted-set sliding window
or `INCR` + `EXPIRE` fixed window (ideally in a Lua script for atomicity), keyed by user ID
once authentication exists, and register it in `build_rate_limiters`. No route changes needed.

## Path to asynchronous processing

Today `/summarize` is synchronous (it runs in a worker thread so the event loop is not
blocked). `DocumentService.summarize()` is already the self-contained unit of work. To scale:

1. `POST /summarize` creates a `ProcessingJob`, enqueues it (Redis + RQ/Celery/ARQ, or SQS),
   and returns `202` with a job ID.
2. A worker process runs `DocumentService.summarize()`; status moves
   `uploaded → processing → completed/failed` (the repository already models this).
3. Clients poll `GET …/summary` (or a job endpoint) or receive a webhook/SSE/WebSocket update.
4. Move state to PostgreSQL and originals to object storage so API and worker processes share
   them (the in-memory repository does not cross processes).
5. Add idempotency keys, retry/dead-letter policies, global concurrency limits to respect the
   provider rate limit, and per-user quotas.

## Persistence and future features

`DocumentRepository` is the seam for a database. A PostgreSQL implementation (SQLAlchemy)
would back `User`, `Document`, `Summary` and `ProcessingJob` tables with the same method
surface; `DocumentRecord` maps to `Document`, `SummaryResponse` to `Summary`. Extensions:

| Feature | Where it fits |
|---|---|
| Authentication / user storage | Replace `get_current_principal`; add `owner_id` to records; key storage and rate limits by user |
| PostgreSQL / history | New repository implementation + migrations (Alembic) |
| Redis / workers | Rate limiter implementation; job queue (above) |
| RAG / semantic search | Embed chunks from `ChunkingService`; vector store behind a new repository/service; Q&A service reusing `LLMProvider.generate` |
| Streaming | Add a streaming method to `LLMProvider`; SSE route |
| OCR | New extractor for image-only PDFs behind `DocumentExtractor` |
| Export to PDF/DOCX | Renderer service consuming `SummaryResponse` |
| Token/usage tracking | Already collected per summary (`metadata.usage`); persist per user |
| Multi-document, comparison | New service composing `SummarizationService` calls |

## Known limitations

- In-memory metadata/summaries are lost on restart (original files remain on disk); single
  process only.
- No OCR: scanned PDFs are rejected. Encrypted PDFs are rejected unless the password is empty.
- DOCX has no reliable page numbers, so references use sections only. Headers/footers,
  text boxes and nested tables are not extracted.
- Sentence splitting is heuristic; chunk size is approximate.
- Synchronous summarisation: long documents can take tens of seconds.
- Map-reduce fails the whole request if one chunk fails after retries (no partial results).
- Summaries can contain errors (see above).

## Deployment

```bash
docker build -t ai-document-summarizer .
docker run -d --name summarizer -p 8000:8000 \
  -e XAI_API_KEY="$XAI_API_KEY" \
  -v summarizer-uploads:/data/uploads \
  ai-document-summarizer
curl http://localhost:8000/health
```

The image runs as a non-root user and includes a health check. Provide secrets through your
platform's secret manager (not the image). Run behind a TLS-terminating reverse proxy that
also enforces body-size limits; set `TRUST_PROXY_HEADERS=true` only if that proxy sets
`X-Forwarded-For` reliably. With the in-memory repository, run **a single worker**
(`uvicorn` default); multiple workers need the PostgreSQL/Redis changes above. A
`docker-compose.yml` with PostgreSQL/Redis is deliberately omitted until those services are used.
