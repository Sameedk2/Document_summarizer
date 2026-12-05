"""Security helpers: filename sanitising, client identification, principals."""

import os
import re
from dataclasses import dataclass

from fastapi import Request

MAX_FILENAME_LENGTH = 100
DEFAULT_FILENAME = "document"

# Keep letters (any script), digits, underscore, dot, hyphen and space.
_UNSAFE_FILENAME_CHARS = re.compile(r"[^\w. -]")
_REPEATED_UNDERSCORES = re.compile(r"_{2,}")
_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{8,64}$")


def sanitize_filename(raw: str | None) -> str:
    """Return a display-safe filename.

    Strips any directory component (both ``/`` and ``\\``), removes control and
    unusual characters, and bounds the length. The result is only ever used for
    display; stored files are named by generated UUIDs.
    """
    name = (raw or "").replace("\\", "/").rsplit("/", 1)[-1]
    name = _UNSAFE_FILENAME_CHARS.sub("_", name)
    name = _REPEATED_UNDERSCORES.sub("_", name).strip(" .")
    if len(name) > MAX_FILENAME_LENGTH:
        stem, ext = os.path.splitext(name)
        if len(ext) < MAX_FILENAME_LENGTH // 2:
            name = stem[: MAX_FILENAME_LENGTH - len(ext)] + ext
        else:
            name = name[:MAX_FILENAME_LENGTH]
    return name or DEFAULT_FILENAME


def is_valid_request_id(value: str | None) -> bool:
    return bool(value and _REQUEST_ID_PATTERN.match(value))


def get_client_id(request: Request, *, trust_proxy_headers: bool) -> str:
    """Identify the caller for rate limiting.

    ``X-Forwarded-For`` is only honoured when explicitly enabled, because
    clients can otherwise spoof it to evade limits.
    """
    if trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@dataclass(frozen=True, slots=True)
class Principal:
    """The caller. Placeholder for future authentication (JWT/API keys)."""

    id: str = "anonymous"
