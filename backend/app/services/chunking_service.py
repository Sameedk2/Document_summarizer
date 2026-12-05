"""Sentence-aware chunking with overlap that preserves page metadata."""

from dataclasses import dataclass
from itertools import groupby

from app.models.domain import ExtractedDocument, TextChunk
from app.utils.text_processing import hard_split, page_marker, split_sentences


@dataclass(frozen=True, slots=True)
class _Unit:
    """A sentence (or word-split fragment) tagged with its source page."""

    page: int | None
    text: str

    @property
    def cost(self) -> int:
        return len(self.text) + 1  # +1 for the joining space


class ChunkingService:
    """Splits documents into chunks of roughly ``chunk_size`` characters.

    Size is measured on content; ``[Page N]`` markers and separators add a few
    characters, so chunk size is a soft target rather than a hard byte limit.
    """

    def __init__(self, chunk_size: int, overlap: int) -> None:
        if overlap >= chunk_size:
            raise ValueError("overlap must be smaller than chunk_size")
        self._size = chunk_size
        self._overlap = overlap

    def chunk(self, document: ExtractedDocument) -> list[TextChunk]:
        chunks: list[TextChunk] = []
        current: list[_Unit] = []
        current_cost = 0
        for unit in self._units(document):
            if current and current_cost + unit.cost > self._size:
                chunks.append(self._build(len(chunks), current))
                current = self._overlap_tail(current, self._size - unit.cost)
                current_cost = sum(u.cost for u in current)
            current.append(unit)
            current_cost += unit.cost
        if current:
            chunks.append(self._build(len(chunks), current))
        return chunks

    def _units(self, document: ExtractedDocument) -> list[_Unit]:
        limit = self._size - 1
        units: list[_Unit] = []
        for page in document.pages:
            for sentence in split_sentences(page.text):
                pieces = [sentence] if len(sentence) <= limit else hard_split(sentence, limit)
                units.extend(_Unit(page.page_number, piece) for piece in pieces)
        return units

    def _overlap_tail(self, units: list[_Unit], room: int) -> list[_Unit]:
        """Trailing units (up to the overlap budget) to repeat in the next chunk."""
        budget = min(self._overlap, room)
        tail: list[_Unit] = []
        used = 0
        for unit in reversed(units):
            if used + unit.cost > budget:
                break
            tail.append(unit)
            used += unit.cost
        tail.reverse()
        return tail

    @staticmethod
    def _build(index: int, units: list[_Unit]) -> TextChunk:
        sections = []
        for page, group in groupby(units, key=lambda u: u.page):
            body = " ".join(u.text for u in group)
            sections.append(body if page is None else f"{page_marker(page)}\n{body}")
        pages = [u.page for u in units if u.page is not None]
        return TextChunk(
            index=index,
            text="\n\n".join(sections),
            page_start=pages[0] if pages else None,
            page_end=pages[-1] if pages else None,
        )
