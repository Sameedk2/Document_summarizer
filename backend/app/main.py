"""Application factory and composition root (manual dependency wiring)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import documents, health, summarization
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware
from app.core.rate_limit import InMemorySlidingWindowLimiter, RateLimiter
from app.repositories.document_repository import InMemoryDocumentRepository
from app.repositories.file_storage import LocalFileStorage
from app.services.chunking_service import ChunkingService
from app.services.document_service import DocumentService
from app.services.extraction_service import ExtractionService
from app.services.llm_provider import LLMProvider
from app.services.summarization_service import SummarizationService
from app.services.xai_service import XAIService

API_DESCRIPTION = """
Upload documents (PDF, DOCX, TXT, Markdown) and get **structured, validated AI
summaries** with page-level source references.

* Large documents are chunked and summarised with a map-reduce strategy.
* AI output is validated against a schema; malformed output is retried.
* All errors share one envelope: `{"error": {"code", "message", "request_id"}}`.

AI summaries can contain mistakes. Verify important claims against the
source references.
"""

TAGS_METADATA = [
    {"name": "Health", "description": "Service health."},
    {"name": "Documents", "description": "Upload documents and inspect their status."},
    {"name": "Summarization", "description": "Generate and retrieve structured summaries."},
]


def build_rate_limiters(settings: Settings) -> dict[str, RateLimiter]:
    if not settings.rate_limit_enabled:
        return {}
    return {
        "default": InMemorySlidingWindowLimiter(settings.rate_limit_requests_per_minute),
        "summarize": InMemorySlidingWindowLimiter(settings.rate_limit_summarize_per_minute),
    }


def create_app(
    settings: Settings | None = None, llm_provider: LLMProvider | None = None
) -> FastAPI:
    """Build the app. Tests pass their own settings and a fake ``llm_provider``."""
    settings = settings or get_settings()
    configure_logging(settings.log_level, json_logs=settings.log_json)

    llm = llm_provider or XAIService(settings)
    chunker = ChunkingService(settings.chunk_size_chars, settings.chunk_overlap_chars)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        close = getattr(llm, "close", None)
        if callable(close):
            close()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=API_DESCRIPTION,
        openapi_tags=TAGS_METADATA,
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.rate_limiters = build_rate_limiters(settings)
    app.state.document_service = DocumentService(
        settings=settings,
        repository=InMemoryDocumentRepository(),
        storage=LocalFileStorage(settings.upload_dir),
        extraction=ExtractionService(settings),
        summarization=SummarizationService(llm, chunker, settings),
    )

    app.add_middleware(RequestContextMiddleware)
    if settings.cors_allow_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_allow_origins,
            allow_methods=["GET", "POST"],
            allow_headers=["*"],
            # Let browser clients read the correlation ID and rate-limit hint.
            expose_headers=["X-Request-ID", "Retry-After"],
        )
    register_exception_handlers(app)

    api_v1 = APIRouter(prefix="/api/v1")
    api_v1.include_router(documents.router)
    api_v1.include_router(summarization.router)
    app.include_router(health.router)
    app.include_router(api_v1)
    return app
