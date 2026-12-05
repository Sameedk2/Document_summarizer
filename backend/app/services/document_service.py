"""Document use-cases: upload, retrieve, summarise.

``summarize`` is the unit of work a background worker would execute once the
API is made asynchronous (see README).
"""

import logging
import time
from datetime import datetime, timezone
from uuid import UUID, uuid4

from app.core.config import Settings
from app.core.errors import AppError, DocumentTooLongError, SummaryNotFoundError
from app.models.domain import DocumentRecord
from app.models.schemas import (
    SummarizationOptions,
    SummaryMetadata,
    SummaryResponse,
)
from app.repositories.document_repository import DocumentRepository
from app.repositories.file_storage import LocalFileStorage
from app.services.extraction_service import ExtractionService
from app.services.summarization_service import SummarizationService
from app.utils.file_validation import validate_upload

logger = logging.getLogger(__name__)


class DocumentService:
    def __init__(
        self,
        settings: Settings,
        repository: DocumentRepository,
        storage: LocalFileStorage,
        extraction: ExtractionService,
        summarization: SummarizationService,
    ) -> None:
        self._settings = settings
        self._repository = repository
        self._storage = storage
        self._extraction = extraction
        self._summarization = summarization

    def upload(self, filename: str | None, content_type: str | None, content: bytes) -> DocumentRecord:
        started = time.perf_counter()
        validated = validate_upload(
            filename,
            content_type,
            content,
            max_bytes=self._settings.max_upload_bytes,
            max_docx_uncompressed_bytes=self._settings.max_docx_uncompressed_bytes,
        )
        extracted = self._extraction.extract(validated.file_type, content)
        if extracted.character_count > self._settings.max_document_chars:
            raise DocumentTooLongError()

        document_id = uuid4()
        self._storage.save(document_id, validated.file_type, content)
        record = DocumentRecord(
            document_id=document_id,
            filename=validated.filename,
            file_type=validated.file_type,
            size_bytes=validated.size_bytes,
            page_count=extracted.page_count,
            character_count=extracted.character_count,
            created_at=datetime.now(timezone.utc),
            document=extracted,
        )
        self._repository.add(record)
        logger.info(
            "document_uploaded",
            extra={
                "document_id": str(document_id),
                "file_type": validated.file_type.value,
                "size_bytes": validated.size_bytes,
                "character_count": record.character_count,
                "duration_ms": round((time.perf_counter() - started) * 1000, 1),
            },
        )
        return record

    def get(self, document_id: UUID) -> DocumentRecord:
        return self._repository.get(document_id)

    def summarize(self, document_id: UUID, options: SummarizationOptions) -> SummaryResponse:
        record = self._repository.begin_processing(document_id)
        started = time.perf_counter()
        extra = {"document_id": str(document_id)}
        logger.info("summarization_started", extra=extra)
        try:
            result = self._summarization.summarize(record.document, options)
        except AppError as exc:
            self._repository.fail_processing(document_id, exc.code)
            logger.warning("summarization_failed", extra={**extra, "error_code": exc.code})
            raise
        except Exception:
            self._repository.fail_processing(document_id, AppError.code)
            raise

        elapsed = time.perf_counter() - started
        response = SummaryResponse(
            document_id=document_id,
            options=options,
            summary=result.summary,
            metadata=SummaryMetadata(
                model=self._summarization.model_name,
                strategy=result.strategy,
                chunk_count=result.chunk_count,
                generated_at=datetime.now(timezone.utc),
                processing_seconds=round(elapsed, 2),
                usage=result.usage,
                warnings=result.warnings,
            ),
        )
        self._repository.complete_processing(document_id, response)
        logger.info(
            "summarization_succeeded",
            extra={**extra, "duration_ms": round(elapsed * 1000, 1)},
        )
        return response

    def get_summary(self, document_id: UUID) -> SummaryResponse:
        record = self._repository.get(document_id)
        if record.summary is None:
            raise SummaryNotFoundError()
        return record.summary
