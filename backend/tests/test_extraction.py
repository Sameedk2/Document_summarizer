import pytest

from app.core.config import Settings
from app.core.errors import CorruptDocumentError, EmptyDocumentError, DocumentTooLongError
from app.models.schemas import DocumentType
from app.services.extraction_service import ExtractionService
from tests.conftest import make_docx, make_pdf


@pytest.fixture
def extractor() -> ExtractionService:
    return ExtractionService(Settings(_env_file=None, max_pdf_pages=3))


def test_pdf_preserves_page_boundaries(extractor):
    doc = extractor.extract(DocumentType.PDF, make_pdf(["First page text.", "Second page text."]))
    assert doc.page_count == 2
    assert [p.page_number for p in doc.pages] == [1, 2]
    assert "First page text." in doc.pages[0].text
    assert "Second page text." in doc.pages[1].text


def test_pdf_with_blank_pages_keeps_original_numbers(extractor):
    doc = extractor.extract(DocumentType.PDF, make_pdf(["", "Only second."]))
    assert doc.page_count == 2
    assert [p.page_number for p in doc.pages] == [2]


def test_pdf_with_no_text_is_empty_document(extractor):
    with pytest.raises(EmptyDocumentError):
        extractor.extract(DocumentType.PDF, make_pdf([""]))


def test_corrupt_pdf(extractor):
    with pytest.raises(CorruptDocumentError):
        extractor.extract(DocumentType.PDF, b"%PDF-1.4\nthis is not really a pdf")


def test_pdf_page_limit(extractor):
    with pytest.raises(DocumentTooLongError):
        extractor.extract(DocumentType.PDF, make_pdf(["a", "b", "c", "d"]))


def test_docx_extraction_marks_headings(extractor):
    doc = extractor.extract(DocumentType.DOCX, make_docx(["Body paragraph."], heading="Intro"))
    assert doc.page_count is None
    assert doc.pages[0].page_number is None
    assert "## Intro" in doc.pages[0].text
    assert "Body paragraph." in doc.pages[0].text


def test_docx_with_valid_zip_but_bad_content_is_corrupt(extractor):
    import io, zipfile

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("word/document.xml", "<not-valid")
    with pytest.raises(CorruptDocumentError):
        extractor.extract(DocumentType.DOCX, buffer.getvalue())


def test_empty_docx(extractor):
    with pytest.raises(EmptyDocumentError):
        extractor.extract(DocumentType.DOCX, make_docx([]))


def test_txt_and_markdown_normalisation(extractor):
    doc = extractor.extract(DocumentType.TXT, "\ufeffLine one.\r\n\r\n\r\n\r\nLine   two.\x00".encode())
    assert doc.pages[0].text == "Line one.\n\nLine two."
    md = extractor.extract(DocumentType.MARKDOWN, b"# Title\n\nSome *text*.")
    assert md.pages[0].text.startswith("# Title")


def test_whitespace_only_text_is_empty(extractor):
    with pytest.raises(EmptyDocumentError):
        extractor.extract(DocumentType.TXT, b"   \n\n  ")
