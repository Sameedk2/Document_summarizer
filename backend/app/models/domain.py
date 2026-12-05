"""Internal domain objects. These are not API contracts; see ``schemas.py``."""

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from app.models.schemas import DocumentType, ProcessingStatus, SummaryResponse


@dataclass(frozen=True, slots=True)
class PageText:
    """Text of one page. ``page_number`` is None for formats without pages."""

    page_number: int | None
    text: str


@dataclass(frozen=True, slots=True)
class ExtractedDocument:
    """Normalised extraction result shared by all file formats."""

    pages: tuple[PageText, ...]
    page_count: int | None = None
    metadata: dict[str, str] = field(default_factory=dict)

    @property
    def character_count(self) -> int:
        return sum(len(page.text) for page in self.pages)

    @property
    def page_numbers(self) -> frozenset[int]:
        return frozenset(p.page_number for p in self.pages if p.page_number is not None)


@dataclass(frozen=True, slots=True)
class TextChunk:
    index: int
    text: str
    page_start: int | None
    page_end: int | None


@dataclass(slots=True)
class DocumentRecord:
    """Aggregate stored by the repository (future ``Document`` table)."""

    document_id: UUID
    filename: str
    file_type: DocumentType
    size_bytes: int
    page_count: int | None
    character_count: int
    created_at: datetime
    document: ExtractedDocument
    status: ProcessingStatus = ProcessingStatus.UPLOADED
    summary: SummaryResponse | None = None
    last_error_code: str | None = None
