"""FastAPI dependencies: dependency injection and cross-cutting guards."""

import math
from collections.abc import Callable
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Path, Request

from app.core.config import Settings
from app.core.errors import InvalidDocumentIdError, RateLimitExceededError
from app.core.security import Principal, get_client_id
from app.services.document_service import DocumentService


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_document_service(request: Request) -> DocumentService:
    return request.app.state.document_service


def get_current_principal() -> Principal:
    """Extension point: replace with JWT/API-key authentication."""
    return Principal()


def parse_document_id(
    document_id: Annotated[str, Path(description="Document identifier (UUID).")],
) -> UUID:
    try:
        return UUID(document_id)
    except ValueError:
        raise InvalidDocumentIdError() from None


def rate_limit(scope: str) -> Callable[[Request], None]:
    """Build a dependency that applies the limiter registered under ``scope``."""

    def dependency(request: Request) -> None:
        limiter = request.app.state.rate_limiters.get(scope)
        if limiter is None:
            return
        settings: Settings = request.app.state.settings
        client = get_client_id(request, trust_proxy_headers=settings.trust_proxy_headers)
        result = limiter.check(f"{scope}:{client}")
        if not result.allowed:
            retry_after = max(1, math.ceil(result.retry_after_seconds))
            raise RateLimitExceededError(headers={"Retry-After": str(retry_after)})

    return dependency


SettingsDep = Annotated[Settings, Depends(get_settings)]
DocumentServiceDep = Annotated[DocumentService, Depends(get_document_service)]
DocumentIdDep = Annotated[UUID, Depends(parse_document_id)]
