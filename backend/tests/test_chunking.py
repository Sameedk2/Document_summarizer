import pytest

from app.models.domain import ExtractedDocument, PageText
from app.services.chunking_service import ChunkingService

MARKER_ALLOWANCE = 40


def doc(*pages: tuple[int | None, str]) -> ExtractedDocument:
    return ExtractedDocument(tuple(PageText(n, t) for n, t in pages))


def sentences(count: int, prefix: str = "S") -> str:
    return " ".join(f"{prefix}{i} is a complete sentence." for i in range(count))


def test_small_document_is_one_chunk():
    chunks = ChunkingService(1000, 100).chunk(doc((None, "One sentence. Two sentences.")))
    assert len(chunks) == 1
    assert chunks[0].page_start is None


def test_chunks_respect_size_and_end_on_sentence_boundaries():
    chunks = ChunkingService(200, 50).chunk(doc((None, sentences(60))))
    assert len(chunks) > 1
    for chunk in chunks:
        assert len(chunk.text) <= 200 + MARKER_ALLOWANCE
        assert chunk.text.endswith(".")


def test_overlap_repeats_trailing_sentences():
    chunks = ChunkingService(200, 80).chunk(doc((None, sentences(60))))
    first_last_sentence = chunks[0].text.split(". ")[-1]
    assert first_last_sentence.strip(".") in chunks[1].text


def test_zero_overlap_has_no_repetition():
    chunks = ChunkingService(200, 0).chunk(doc((None, sentences(40))))
    all_text = " ".join(c.text for c in chunks)
    assert all_text.count("S7 is a complete sentence.") == 1


def test_page_metadata_and_markers():
    pages = [(1, sentences(8, "A")), (2, sentences(8, "B")), (3, sentences(8, "C"))]
    chunks = ChunkingService(300, 60).chunk(doc(*pages))
    assert chunks[0].page_start == 1
    assert chunks[-1].page_end == 3
    assert "[Page 1]" in chunks[0].text
    for chunk in chunks:
        assert chunk.page_start <= chunk.page_end


def test_long_sentence_is_split_on_word_boundaries():
    long_sentence = " ".join(["word"] * 500) + "."
    chunks = ChunkingService(200, 20).chunk(doc((None, long_sentence)))
    assert len(chunks) > 1
    assert all(len(c.text) <= 200 + MARKER_ALLOWANCE for c in chunks)


def test_unbroken_token_longer_than_chunk_is_hard_split():
    chunks = ChunkingService(100, 10).chunk(doc((None, "x" * 450)))
    assert len(chunks) >= 5
    assert all(len(c.text) <= 100 + MARKER_ALLOWANCE for c in chunks)


def test_chunk_indexes_are_sequential():
    chunks = ChunkingService(200, 50).chunk(doc((None, sentences(50))))
    assert [c.index for c in chunks] == list(range(len(chunks)))


def test_no_content_is_lost():
    text = sentences(80)
    chunks = ChunkingService(250, 60).chunk(doc((None, text)))
    joined = " ".join(c.text for c in chunks)
    for i in range(80):
        assert f"S{i} is a complete sentence." in joined


def test_overlap_must_be_smaller_than_size():
    with pytest.raises(ValueError):
        ChunkingService(100, 100)
