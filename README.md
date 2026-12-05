# AI Document Summarizer

An AI-powered document summarization application built with React and FastAPI. Upload PDF, DOCX, TXT and Markdown documents and generate structured summaries using xAI's Grok models, with key points, topics, action items, caveats and source references.

**Stack:** FastAPI · Python 3.12 · Pydantic v2 · HTTPX · xAI Grok · React · TypeScript · Vite · Tailwind CSS v4 · TanStack Query · Motion · Pytest

## Features

- Upload PDF, DOCX, TXT and Markdown with strict file validation
- Structured summaries with title, overview, executive summary, key points, topics and action items
- Page-level source references for PDF documents
- Single-pass summarization for shorter documents and map-reduce for longer documents
- Sentence-aware chunking with overlap and page metadata
- Pydantic schema validation with automatic repair retries for invalid AI responses
- Customizable summary length and writing style
- Document library with browser local storage
- Light and dark themes
- Rate limiting, structured logging and consistent API errors

## Quick start

```bash
# Backend
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
# Add XAI_API_KEY to .env
uvicorn app.main:create_app --factory --reload --port 8000

# Frontend (new terminal)
cd frontend
npm install
npm run dev
```

Web: [http://localhost:5173](http://localhost:5173)

API docs: [http://localhost:8000/docs](http://localhost:8000/docs)

Requires Python 3.12+, Node.js and an xAI API key for summarization.

## Architecture

```text
backend/
  app/
    api/             routes, dependencies and responses
    core/            configuration, security, errors and logging
    models/          Pydantic schemas and domain models
    services/        extraction, chunking and summarization
    repositories/    document storage and repository interfaces
    prompts/         summarization prompts
    utils/           file validation and text processing
  tests/             backend test suite

frontend/
  src/
    lib/api/         typed API client, endpoints and error handling
    hooks/           queries, upload state and theme
    components/      UI primitives and feature components
    pages/           Home, Document, Library and NotFound
```

The frontend communicates exclusively with the backend API. Components use hooks rather than calling `fetch` directly. Vite proxies `/api` and `/health` to the backend during development, avoiding separate CORS configuration.

## AI summarization

- **Short documents:** A single structured Grok API call generates the summary.
- **Long documents:** Map-reduce processing splits documents into overlapping chunks, summarizes them in parallel, consolidates notes when necessary, and generates the final summary.
- **Validation:** Every AI response is checked against Pydantic schemas, with automatic repair retries for invalid output.
- **Source references:** Page references are checked against available document pages.

These safeguards reduce hallucinations but do not eliminate them. Important claims should be verified against the original document.

## Testing

- **Backend:** 112 automated tests covering extraction, validation, chunking, summarization, rate limiting and API behaviour.
- **Frontend:** `npm test`, `npm run typecheck` and `npm run build`.
- **AI provider:** All backend tests mock the xAI API; no real API calls are made during testing.

## Security

- Strict file validation using extensions, MIME types and content inspection
- Upload size limits and DOCX zip-bomb protection
- API keys loaded through environment variables
- Secrets and document content excluded from application logs
- Sanitized filenames and UUID-based file storage
- Consistent error responses without exposed stack traces
- Per-client rate limiting, with stricter limits for summarization

Authentication and per-user document authorization are not implemented yet.

## Frontend

```bash
cd frontend
npm install
npm run dev
npm run build
npm run preview
npm run typecheck
npm test
```

## Deployment

```bash
cd backend
docker build -t ai-document-summarizer .
docker run -d -p 8000:8000 \
  -e XAI_API_KEY="$XAI_API_KEY" \
  -v summarizer-uploads:/data/uploads \
  ai-document-summarizer
```

For production, serve the frontend and API behind a reverse proxy with HTTPS. Set `VITE_API_BASE_URL` at build time if the API uses a separate origin and configure the backend's `CORS_ALLOW_ORIGINS` accordingly.

## Notes

Document metadata and summaries are currently stored in memory and are lost when the backend restarts. Original uploaded files are stored separately. Scanned PDFs requiring OCR are not supported. Summaries are AI-generated and should be checked against their source documents.
