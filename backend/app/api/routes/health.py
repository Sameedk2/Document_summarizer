from fastapi import APIRouter

from app.api.dependencies import SettingsDep
from app.models.schemas import HealthResponse

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Liveness check",
    description="Returns 200 when the service is running. Does not call external services.",
)
def health(settings: SettingsDep) -> HealthResponse:
    return HealthResponse(status="healthy", version=settings.app_version)
