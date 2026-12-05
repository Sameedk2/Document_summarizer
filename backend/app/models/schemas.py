"""Pydantic models: API contracts and the validated structure of AI output."""

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class DocumentType(StrEnum):
    PDF = "pdf"
    DOCX = "docx"
    TXT = "txt"
    MARKDOWN = "markdown"


class ProcessingStatus(StrEnum):
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class SummaryLength(StrEnum):
    SHORT = "short"
    MEDIUM = "medium"
    DETAILED = "detailed"


class SummaryStyle(StrEnum):
    PROFESSIONAL = "professional"
    SIMPLE = "simple"
    TECHNICAL = "technical"
    EXECUTIVE = "executive"


class SummaryStrategy(StrEnum):
    SINGLE_PASS = "single_pass"
    MAP_REDUCE = "map_reduce"


# --- Requests ---------------------------------------------------------------------
class SummarizationOptions(BaseModel):
    """Options controlling the generated summary. Unknown fields are rejected."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "length": "medium",
                    "style": "executive",
                    "include_key_points": True,
                    "include_topics": True,
                    "include_action_items": True,
                    "include_source_references": True,
                }
            ]
        },
    )

    length: SummaryLength = Field(SummaryLength.MEDIUM, description="Target summary length.")
    style: SummaryStyle = Field(SummaryStyle.PROFESSIONAL, description="Writing style.")
    include_key_points: bool = Field(True, description="Include key points.")
    include_topics: bool = Field(True, description="Include important topics.")
    include_action_items: bool = Field(True, description="Include action items.")
    include_source_references: bool = Field(
        True, description="Include page/section references for key claims."
    )


# --- AI output (validated) ------------------------------------------------------------
class SourceReference(BaseModel):
    page: int | None = Field(None, ge=1, description="1-based page number, when known.")
    section: str | None = Field(None, description="Section or heading, when known.")
    claim: str = Field(..., min_length=1, description="The claim this reference supports.")

    model_config = ConfigDict(str_strip_whitespace=True)


class StructuredSummary(BaseModel):
    """The final structured summary. Produced by the LLM and strictly validated."""

    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(..., min_length=1, max_length=300)
    overview: str = Field(..., min_length=1)
    executive_summary: str = Field(..., min_length=1)
    key_points: list[str] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    action_items: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    caveats: list[str] = Field(
        default_factory=list, description="Uncertainties, gaps or ambiguities in the source."
    )
    source_references: list[SourceReference] = Field(default_factory=list)


class ChunkNotes(BaseModel):
    """Intermediate (map-phase) notes for one chunk. Internal, never returned."""

    model_config = ConfigDict(str_strip_whitespace=True)

    summary: str = Field(..., min_length=1)
    key_facts: list[str] = Field(default_factory=list)
    figures_and_dates: list[str] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    action_items: list[str] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)
    references: list[SourceReference] = Field(default_factory=list)


# --- Responses -------------------------------------------------------------------------
class TokenUsage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

    def __add__(self, other: "TokenUsage") -> "TokenUsage":
        return TokenUsage(
            prompt_tokens=self.prompt_tokens + other.prompt_tokens,
            completion_tokens=self.completion_tokens + other.completion_tokens,
            total_tokens=self.total_tokens + other.total_tokens,
        )


class DocumentMetadata(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "examples": [
                {
                    "document_id": "3f2b8c1e-5a7d-4e0b-9c63-1d2f4a8b9e10",
                    "filename": "annual-report.pdf",
                    "file_type": "pdf",
                    "size_bytes": 482133,
                    "page_count": 24,
                    "character_count": 58211,
                    "status": "uploaded",
                    "created_at": "2026-10-03T09:30:00Z",
                    "last_error_code": None,
                }
            ]
        },
    )

    document_id: UUID
    filename: str
    file_type: DocumentType
    size_bytes: int
    page_count: int | None = Field(None, description="Known for PDFs; null for other formats.")
    character_count: int
    status: ProcessingStatus
    created_at: datetime
    last_error_code: str | None = Field(None, description="Error code of the last failed run.")


class SummaryMetadata(BaseModel):
    model: str
    strategy: SummaryStrategy
    chunk_count: int
    generated_at: datetime
    processing_seconds: float
    usage: TokenUsage
    warnings: list[str] = Field(default_factory=list)


class SummaryResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "document_id": "3f2b8c1e-5a7d-4e0b-9c63-1d2f4a8b9e10",
                    "options": {"length": "medium", "style": "executive"},
                    "summary": {
                        "title": "FY2025 Annual Report Summary",
                        "overview": "Annual report of Acme Corp covering fiscal 2025.",
                        "executive_summary": "Revenue grew 12% to $4.2B ...",
                        "key_points": ["Revenue grew 12% year over year."],
                        "topics": ["Financial results", "Strategy"],
                        "action_items": ["Board to approve the FY2026 budget by March."],
                        "keywords": ["revenue", "growth"],
                        "caveats": ["Segment margins are not disclosed."],
                        "source_references": [
                            {"page": 3, "section": "Financial Highlights",
                             "claim": "Revenue grew 12% year over year."}
                        ],
                    },
                    "metadata": {
                        "model": "grok-4",
                        "strategy": "map_reduce",
                        "chunk_count": 5,
                        "generated_at": "2026-10-03T09:31:10Z",
                        "processing_seconds": 14.2,
                        "usage": {"prompt_tokens": 21000, "completion_tokens": 2400,
                                  "total_tokens": 23400},
                        "warnings": [],
                    },
                }
            ]
        }
    )

    document_id: UUID
    options: SummarizationOptions
    summary: StructuredSummary
    metadata: SummaryMetadata


class HealthResponse(BaseModel):
    status: str = "healthy"
    version: str


class ErrorBody(BaseModel):
    code: str
    message: str
    request_id: str | None = None
    details: list[dict[str, str]] | None = None


class ErrorResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "error": {
                        "code": "DOCUMENT_TOO_LARGE",
                        "message": "The uploaded document exceeds the maximum allowed size.",
                        "request_id": "9c1f0f6d3b7a4e2c8a5d6e7f80910203",
                    }
                }
            ]
        }
    )

    error: ErrorBody
