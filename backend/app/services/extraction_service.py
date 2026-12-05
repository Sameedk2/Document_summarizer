"""Format-specific text extraction producing a normalised ``ExtractedDocument``."""

import io
import logging
from typing import Protocol

from docx import Document as load_docx
from docx.table import Table
from docx.text.paragraph import Paragraph
from pypdf import PasswordType, PdfReader
from pypdf.errors import PyPdfError

from app.core.config import Settings
from app.core.errors import (
    AppError,
    CorruptDocumentError,
    DocumentTooLongError,
    EmptyDocumentError,
    EncryptedDocumentError,
    ExtractionFailedError,
    InvalidFileContentError,
)
from app.models.domain import ExtractedDocument, PageText
from app.models.schemas import DocumentType
from app.utils.text_processing import normalize_text

logger = logging.getLogger(__name__)


class DocumentExtractor(Protocol):
    def extract(self, content: bytes) -> ExtractedDocument: ...


class PdfExtractor:
    """Extracts text per page so page numbers survive for source references."""

    def __init__(self, max_pages: int) -> None:
        self._max_pages = max_pages

    def extract(self, content: bytes) -> ExtractedDocument:
        try:
            reader = PdfReader(io.BytesIO(content), strict=False)
            if reader.is_encrypted and not self._try_decrypt(reader):
                raise EncryptedDocumentError()
            page_count = len(reader.pages)
            if page_count > self._max_pages:
                raise DocumentTooLongError(
                    f"The PDF has more than the maximum of {self._max_pages} pages."
                )
            pages = []
            for number, page in enumerate(reader.pages, start=1):
                text = normalize_text(page.extract_text() or "")
                if text:
                    pages.append(PageText(number, text))
            title = (reader.metadata.title if reader.metadata else None) or ""
        except AppError:
            raise
        except PyPdfError:
            raise CorruptDocumentError() from None
        except Exception:  # noqa: BLE001 - third-party parsers can raise anything
            logger.exception("pdf_extraction_failed")
            raise ExtractionFailedError() from None
        metadata = {"title": title.strip()} if title.strip() else {}
        return ExtractedDocument(tuple(pages), page_count=page_count, metadata=metadata)

    @staticmethod
    def _try_decrypt(reader: PdfReader) -> bool:
        try:  # PDFs encrypted with an empty user password are readable
            return reader.decrypt("") != PasswordType.NOT_DECRYPTED
        except Exception:  # noqa: BLE001
            return False


class DocxExtractor:
    """Reads paragraphs and tables in document order; headings become ``## ``."""

    def extract(self, content: bytes) -> ExtractedDocument:
        try:
            document = load_docx(io.BytesIO(content))
            blocks: list[str] = []
            for block in document.iter_inner_content():
                if isinstance(block, Paragraph):
                    text = block.text.strip()
                    if text:
                        blocks.append(f"## {text}" if self._is_heading(block) else text)
                elif isinstance(block, Table):
                    blocks.extend(self._table_rows(block))
            title = (document.core_properties.title or "").strip()
        except AppError:
            raise
        except Exception:  # noqa: BLE001 - zip/XML/package errors all mean "unreadable"
            raise CorruptDocumentError() from None
        text = normalize_text("\n\n".join(blocks))
        pages = (PageText(None, text),) if text else ()
        return ExtractedDocument(pages, page_count=None, metadata={"title": title} if title else {})

    @staticmethod
    def _is_heading(paragraph: Paragraph) -> bool:
        style = paragraph.style.name if paragraph.style is not None else ""
        return style.startswith("Heading") or style == "Title"

    @staticmethod
    def _table_rows(table: Table) -> list[str]:
        rows = []
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            if any(cells):
                rows.append(" | ".join(cells))
        return rows


class TextExtractor:
    """Plain text and Markdown (Markdown syntax is kept; LLMs read it well)."""

    def extract(self, content: bytes) -> ExtractedDocument:
        try:
            text = normalize_text(content.decode("utf-8-sig"))
        except UnicodeDecodeError:
            raise InvalidFileContentError("Text files must be UTF-8 encoded.") from None
        pages = (PageText(None, text),) if text else ()
        return ExtractedDocument(pages, page_count=None)


class ExtractionService:
    """Dispatches to the extractor for a file type (strategy pattern)."""

    def __init__(self, settings: Settings) -> None:
        text_extractor = TextExtractor()
        self._extractors: dict[DocumentType, DocumentExtractor] = {
            DocumentType.PDF: PdfExtractor(settings.max_pdf_pages),
            DocumentType.DOCX: DocxExtractor(),
            DocumentType.TXT: text_extractor,
            DocumentType.MARKDOWN: text_extractor,
        }

    def extract(self, file_type: DocumentType, content: bytes) -> ExtractedDocument:
        document = self._extractors[file_type].extract(content)
        if not document.pages:
            raise EmptyDocumentError()
        return document
