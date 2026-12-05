"""Upload validation. The client-supplied filename and MIME type are never trusted."""

import io
import os
import zipfile
from dataclasses import dataclass

from app.core.errors import (
    DocumentTooLargeError,
    EmptyFileError,
    InvalidFileContentError,
    MimeTypeMismatchError,
    UnsupportedFileTypeError,
)
from app.core.security import sanitize_filename
from app.models.schemas import DocumentType

EXTENSION_TO_TYPE: dict[str, DocumentType] = {
    ".pdf": DocumentType.PDF,
    ".docx": DocumentType.DOCX,
    ".txt": DocumentType.TXT,
    ".md": DocumentType.MARKDOWN,
    ".markdown": DocumentType.MARKDOWN,
}

ALLOWED_MIME_TYPES: dict[DocumentType, frozenset[str]] = {
    DocumentType.PDF: frozenset({"application/pdf"}),
    DocumentType.DOCX: frozenset(
        {"application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
    ),
    DocumentType.TXT: frozenset({"text/plain"}),
    DocumentType.MARKDOWN: frozenset({"text/markdown", "text/x-markdown", "text/plain"}),
}

# Clients commonly send these when they do not know the type; extension + content
# sniffing remain authoritative in that case.
_GENERIC_MIME_TYPES = frozenset({"", "application/octet-stream", "binary/octet-stream"})

PDF_MAGIC = b"%PDF-"
PDF_HEADER_WINDOW = 1024  # the spec allows junk before the header
TEXT_SNIFF_WINDOW = 8192
DOCX_MAIN_PART = "word/document.xml"


@dataclass(frozen=True, slots=True)
class ValidatedUpload:
    filename: str
    file_type: DocumentType
    size_bytes: int


def validate_upload(
    filename: str | None,
    content_type: str | None,
    content: bytes,
    *,
    max_bytes: int,
    max_docx_uncompressed_bytes: int,
) -> ValidatedUpload:
    """Validate an upload and return trusted metadata, or raise ``AppError``."""
    if not content:
        raise EmptyFileError()
    if len(content) > max_bytes:
        raise DocumentTooLargeError()

    safe_name = sanitize_filename(filename)
    file_type = _type_from_extension(safe_name)
    _check_declared_mime(file_type, content_type)
    _sniff_content(file_type, content, max_docx_uncompressed_bytes)
    return ValidatedUpload(filename=safe_name, file_type=file_type, size_bytes=len(content))


def _type_from_extension(filename: str) -> DocumentType:
    extension = os.path.splitext(filename)[1].lower()
    try:
        return EXTENSION_TO_TYPE[extension]
    except KeyError:
        raise UnsupportedFileTypeError() from None


def _check_declared_mime(file_type: DocumentType, content_type: str | None) -> None:
    mime = (content_type or "").split(";")[0].strip().lower()
    if mime in _GENERIC_MIME_TYPES:
        return
    if mime not in ALLOWED_MIME_TYPES[file_type]:
        raise MimeTypeMismatchError()


def _sniff_content(file_type: DocumentType, content: bytes, max_docx_bytes: int) -> None:
    if file_type is DocumentType.PDF:
        if PDF_MAGIC not in content[:PDF_HEADER_WINDOW]:
            raise InvalidFileContentError("The file is not a valid PDF.")
    elif file_type is DocumentType.DOCX:
        _sniff_docx(content, max_docx_bytes)
    else:
        _sniff_text(content)


def _sniff_docx(content: bytes, max_uncompressed_bytes: int) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            infos = archive.infolist()
            names = {info.filename for info in infos}
            total_uncompressed = sum(info.file_size for info in infos)
    except zipfile.BadZipFile:
        raise InvalidFileContentError("The file is not a valid DOCX document.") from None
    if DOCX_MAIN_PART not in names:
        raise InvalidFileContentError("The file is not a valid DOCX document.")
    if total_uncompressed > max_uncompressed_bytes:  # zip-bomb protection
        raise DocumentTooLargeError("The document expands to more data than is allowed.")


def _sniff_text(content: bytes) -> None:
    if b"\x00" in content[:TEXT_SNIFF_WINDOW]:
        raise InvalidFileContentError("The file appears to be binary, not text.")
    try:
        content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise InvalidFileContentError("Text files must be UTF-8 encoded.") from None
