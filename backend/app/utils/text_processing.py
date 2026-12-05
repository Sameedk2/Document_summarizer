"""Text normalisation, sentence splitting and LLM-output parsing helpers."""

import json
import re
from collections.abc import Iterable

from app.models.domain import PageText

_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_INLINE_SPACES = re.compile(r"[ \t\u00a0]+")
_SPACES_AROUND_NEWLINE = re.compile(r" ?\n ?")
_BLANK_LINES = re.compile(r"\n{3,}")
_SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+|\n{2,}")
_CODE_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def normalize_text(text: str) -> str:
    """Normalise newlines, strip control characters and collapse whitespace."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _CONTROL_CHARS.sub("", text)
    text = _INLINE_SPACES.sub(" ", text)
    text = _SPACES_AROUND_NEWLINE.sub("\n", text)
    text = _BLANK_LINES.sub("\n\n", text)
    return text.strip()


def split_sentences(text: str) -> list[str]:
    """Heuristic sentence splitter (regex based; abbreviations may split early)."""
    return [part.strip() for part in _SENTENCE_BOUNDARY.split(text) if part and part.strip()]


def hard_split(text: str, limit: int) -> list[str]:
    """Split ``text`` into pieces of at most ``limit`` chars, on word boundaries."""
    pieces: list[str] = []
    current = ""
    for word in text.split():
        while len(word) > limit:  # a single "word" longer than the limit
            if current:
                pieces.append(current)
                current = ""
            pieces.append(word[:limit])
            word = word[limit:]
        candidate = f"{current} {word}".strip()
        if len(candidate) > limit:
            pieces.append(current)
            current = word
        else:
            current = candidate
    if current:
        pieces.append(current)
    return pieces


def page_marker(page_number: int) -> str:
    return f"[Page {page_number}]"


def render_pages(pages: Iterable[PageText]) -> str:
    """Render pages as one string with ``[Page N]`` markers the LLM can cite."""
    parts = []
    for page in pages:
        if page.page_number is None:
            parts.append(page.text)
        else:
            parts.append(f"{page_marker(page.page_number)}\n{page.text}")
    return "\n\n".join(parts)


def extract_json_object(raw: str) -> dict:
    """Parse a JSON object from model output, tolerating code fences and chatter."""
    cleaned = _CODE_FENCE.sub("", raw.strip()).strip()
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start == -1 or end <= start:
            raise ValueError("response does not contain a JSON object") from None
        try:
            data = json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid JSON: {exc.msg}") from None
    if not isinstance(data, dict):
        raise ValueError("top-level JSON value must be an object")
    return data
