"""Document persistence boundary.

The in-memory implementation is thread-safe and suitable for a single process.
Replace it with a SQLAlchemy/PostgreSQL implementation exposing the same
methods; services depend only on this interface.
"""

import threading
from typing import Protocol
from uuid import UUID

from app.core.errors import DocumentNotFoundError, ProcessingInProgressError
from app.models.domain import DocumentRecord
from app.models.schemas import ProcessingStatus, SummaryResponse


class DocumentRepository(Protocol):
    def add(self, record: DocumentRecord) -> None: ...
    def get(self, document_id: UUID) -> DocumentRecord: ...
    def begin_processing(self, document_id: UUID) -> DocumentRecord: ...
    def complete_processing(self, document_id: UUID, summary: SummaryResponse) -> None: ...
    def fail_processing(self, document_id: UUID, error_code: str) -> None: ...


class InMemoryDocumentRepository:
    def __init__(self) -> None:
        self._records: dict[UUID, DocumentRecord] = {}
        self._lock = threading.Lock()

    def add(self, record: DocumentRecord) -> None:
        with self._lock:
            self._records[record.document_id] = record

    def get(self, document_id: UUID) -> DocumentRecord:
        with self._lock:
            return self._get_locked(document_id)

    def begin_processing(self, document_id: UUID) -> DocumentRecord:
        """Atomically claim the document so two requests cannot process it at once."""
        with self._lock:
            record = self._get_locked(document_id)
            if record.status is ProcessingStatus.PROCESSING:
                raise ProcessingInProgressError()
            record.status = ProcessingStatus.PROCESSING
            record.last_error_code = None
            return record

    def complete_processing(self, document_id: UUID, summary: SummaryResponse) -> None:
        with self._lock:
            record = self._get_locked(document_id)
            record.summary = summary
            record.status = ProcessingStatus.COMPLETED

    def fail_processing(self, document_id: UUID, error_code: str) -> None:
        with self._lock:
            record = self._get_locked(document_id)
            record.status = ProcessingStatus.FAILED
            record.last_error_code = error_code

    def _get_locked(self, document_id: UUID) -> DocumentRecord:
        try:
            return self._records[document_id]
        except KeyError:
            raise DocumentNotFoundError() from None
