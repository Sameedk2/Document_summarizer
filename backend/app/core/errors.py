"""Application exceptions and centralised error-response handling.

Every error returned to a client has the shape::

    {"error": {"code": "...", "message": "...", "request_id": "..."}}

Messages are written for API clients and never contain stack traces,
filesystem paths, secrets, or document content.
"""

import logging
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import request_id_ctx

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Base class for all expected, client-facing errors."""

    status_code: int = 500
    code: str = "INTERNAL_ERROR"
    default_message: str = "An unexpected error occurred."

    def __init__(
        self,
        message: str | None = None,
        *,
        details: list[dict[str, str]] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.message = message or self.default_message
        self.details = details
        self.headers = headers
        super().__init__(self.message)


# --- Upload / document errors -------------------------------------------------
class UnsupportedFileTypeError(AppError):
    status_code = 415
    code = "UNSUPPORTED_FILE_TYPE"
    default_message = "Unsupported file type. Allowed types: PDF, DOCX, TXT, Markdown."


class MimeTypeMismatchError(AppError):
    status_code = 415
    code = "MIME_TYPE_MISMATCH"
    default_message = "The declared content type does not match the file extension."


class DocumentTooLargeError(AppError):
    status_code = 413
    code = "DOCUMENT_TOO_LARGE"
    default_message = "The uploaded document exceeds the maximum allowed size."


class EmptyFileError(AppError):
    status_code = 400
    code = "EMPTY_FILE"
    default_message = "The uploaded file is empty."


class InvalidFileContentError(AppError):
    status_code = 422
    code = "INVALID_FILE_CONTENT"
    default_message = "The file content does not match its declared file type."


class CorruptDocumentError(AppError):
    status_code = 422
    code = "CORRUPT_DOCUMENT"
    default_message = "The document appears to be corrupt and could not be read."


class EncryptedDocumentError(AppError):
    status_code = 422
    code = "DOCUMENT_ENCRYPTED"
    default_message = "Password-protected documents are not supported."


class ExtractionFailedError(AppError):
    status_code = 422
    code = "TEXT_EXTRACTION_FAILED"
    default_message = "Text could not be extracted from the document."


class EmptyDocumentError(AppError):
    status_code = 422
    code = "EMPTY_DOCUMENT"
    default_message = (
        "No extractable text was found. Scanned or image-only documents are not supported yet."
    )


class DocumentTooLongError(AppError):
    status_code = 422
    code = "DOCUMENT_TOO_LONG"
    default_message = "The document contains more text than can be processed."


class InvalidDocumentIdError(AppError):
    status_code = 400
    code = "INVALID_DOCUMENT_ID"
    default_message = "The document ID is not a valid UUID."


class DocumentNotFoundError(AppError):
    status_code = 404
    code = "DOCUMENT_NOT_FOUND"
    default_message = "No document exists with the given ID."


class SummaryNotFoundError(AppError):
    status_code = 404
    code = "SUMMARY_NOT_FOUND"
    default_message = "No summary has been generated for this document yet."


class ProcessingInProgressError(AppError):
    status_code = 409
    code = "PROCESSING_IN_PROGRESS"
    default_message = "The document is already being processed."


class StorageError(AppError):
    code = "STORAGE_ERROR"
    default_message = "The document could not be stored."


# --- Infrastructure / AI errors ---------------------------------------------------
class RateLimitExceededError(AppError):
    status_code = 429
    code = "RATE_LIMIT_EXCEEDED"
    default_message = "Too many requests. Please retry later."


class ConfigurationError(AppError):
    status_code = 503
    code = "CONFIGURATION_ERROR"
    default_message = "The AI provider is not configured on the server."


class AIProviderError(AppError):
    status_code = 502
    code = "AI_PROVIDER_ERROR"
    default_message = "The AI provider returned an error."


class AITimeoutError(AppError):
    status_code = 504
    code = "AI_TIMEOUT"
    default_message = "The AI provider did not respond in time."


class AIRateLimitError(AppError):
    status_code = 503
    code = "AI_RATE_LIMITED"
    default_message = "The AI provider is rate limiting requests. Please retry shortly."


class MalformedAIResponseError(AppError):
    status_code = 502
    code = "AI_RESPONSE_INVALID"
    default_message = "The AI provider returned a response that could not be validated."


# --- Response helpers -----------------------------------------------------------------
def error_response(
    status_code: int,
    code: str,
    message: str,
    *,
    details: list[dict[str, str]] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body: dict[str, Any] = {
        "error": {"code": code, "message": message, "request_id": request_id_ctx.get()}
    }
    if details:
        body["error"]["details"] = details
    return JSONResponse(status_code=status_code, content=body, headers=headers)


def internal_error_response() -> JSONResponse:
    return error_response(500, AppError.code, AppError.default_message)


async def _handle_app_error(request: Request, exc: AppError) -> JSONResponse:
    # Tracebacks only for genuinely unexpected failures (HTTP 500); other errors are
    # expected outcomes (bad input, upstream AI problems) and need no stack trace.
    logger.log(
        logging.ERROR if exc.status_code >= 500 else logging.WARNING,
        "request_failed",
        extra={"error_code": exc.code, "status_code": exc.status_code, "path": request.url.path},
        exc_info=exc if exc.status_code == 500 else None,
    )
    return error_response(
        exc.status_code, exc.code, exc.message, details=exc.details, headers=exc.headers
    )


async def _handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    codes = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}
    try:
        message = HTTPStatus(exc.status_code).phrase
    except ValueError:
        message = "HTTP error"
    return error_response(
        exc.status_code,
        codes.get(exc.status_code, "HTTP_ERROR"),
        message,
        headers=dict(exc.headers) if exc.headers else None,
    )


async def _handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    # Only locations and messages are returned; submitted values are never echoed.
    details = [
        {"location": ".".join(str(part) for part in err["loc"]), "message": err["msg"]}
        for err in exc.errors()
    ]
    return error_response(
        422, "VALIDATION_ERROR", "The request is invalid.", details=details
    )


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _handle_app_error)  # type: ignore[arg-type]
    app.add_exception_handler(StarletteHTTPException, _handle_http_exception)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, _handle_validation_error)  # type: ignore[arg-type]
