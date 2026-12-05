"""Reusable OpenAPI error-response documentation."""

from typing import Any

from app.models.schemas import ErrorResponse

_DESCRIPTIONS = {
    400: "Bad request (empty file or invalid document ID).",
    404: "Document or summary not found.",
    409: "The document is already being processed.",
    413: "Document too large.",
    415: "Unsupported file type or content-type mismatch.",
    422: "Validation error, corrupt document, or no extractable text.",
    429: "Rate limit exceeded; see the Retry-After header.",
    502: "The AI provider failed or returned an invalid response.",
    503: "The AI provider is not configured or is rate limiting.",
    504: "The AI provider timed out.",
}


def error_responses(*statuses: int) -> dict[int | str, dict[str, Any]]:
    return {s: {"model": ErrorResponse, "description": _DESCRIPTIONS[s]} for s in statuses}
