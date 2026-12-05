import pytest

from app.core.errors import (
    DocumentTooLargeError,
    EmptyFileError,
    InvalidFileContentError,
    MimeTypeMismatchError,
    UnsupportedFileTypeError,
)
from app.core.security import sanitize_filename
from app.models.schemas import DocumentType
from app.utils.file_validation import validate_upload
from tests.conftest import make_docx, make_pdf

LIMITS = {"max_bytes": 100_000, "max_docx_uncompressed_bytes": 1_000_000}


def validate(name, mime, content, **overrides):
    return validate_upload(name, mime, content, **{**LIMITS, **overrides})


def test_valid_pdf():
    result = validate("a.pdf", "application/pdf", make_pdf(["x"]))
    assert result.file_type is DocumentType.PDF


def test_valid_docx_and_text_types():
    assert validate("a.docx", None, make_docx(["x"])).file_type is DocumentType.DOCX
    assert validate("a.txt", "text/plain; charset=utf-8", b"hi").file_type is DocumentType.TXT
    assert validate("a.md", "text/markdown", b"# hi").file_type is DocumentType.MARKDOWN


def test_generic_octet_stream_is_accepted_when_content_matches():
    assert validate("a.pdf", "application/octet-stream", make_pdf(["x"]))


def test_empty_file():
    with pytest.raises(EmptyFileError):
        validate("a.txt", "text/plain", b"")


def test_oversized_file():
    with pytest.raises(DocumentTooLargeError):
        validate("a.txt", "text/plain", b"a" * 100_001)


@pytest.mark.parametrize("name", ["a.exe", "a", "a.pdf.exe", "noext."])
def test_unsupported_extension(name):
    with pytest.raises(UnsupportedFileTypeError):
        validate(name, None, b"hello")


def test_mime_mismatch():
    with pytest.raises(MimeTypeMismatchError):
        validate("a.pdf", "text/html", make_pdf(["x"]))


def test_pdf_extension_with_text_content_is_rejected():
    with pytest.raises(InvalidFileContentError):
        validate("a.pdf", "application/pdf", b"just text, not a pdf")


def test_docx_that_is_not_a_zip_is_rejected():
    with pytest.raises(InvalidFileContentError):
        validate("a.docx", None, b"not a zip")


def test_binary_and_non_utf8_text_rejected():
    with pytest.raises(InvalidFileContentError):
        validate("a.txt", "text/plain", b"abc\x00def")
    with pytest.raises(InvalidFileContentError):
        validate("a.txt", "text/plain", b"\xff\xfe\xfa invalid")


def test_zip_bomb_protection():
    with pytest.raises(DocumentTooLargeError):
        validate("a.docx", None, make_docx(["x" * 5000]), max_docx_uncompressed_bytes=100)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("../../etc/passwd", "passwd"),
        ("C:\\Users\\me\\report.pdf", "report.pdf"),
        ("my report (final).pdf", "my report _final_.pdf"),
        ("..hidden.txt", "hidden.txt"),
        ("", "document"),
        (None, "document"),
        ("a\x00b\n.txt", "a_b_.txt"),
    ],
)
def test_sanitize_filename(raw, expected):
    assert sanitize_filename(raw) == expected


def test_sanitize_filename_bounds_length():
    assert len(sanitize_filename("a" * 500 + ".pdf")) <= 100
    assert sanitize_filename("a" * 500 + ".pdf").endswith(".pdf")
