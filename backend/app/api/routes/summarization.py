from fastapi import APIRouter, Body, Depends

from app.api.dependencies import DocumentIdDep, DocumentServiceDep, rate_limit
from app.api.responses import error_responses
from app.models.schemas import SummarizationOptions, SummaryResponse

router = APIRouter(prefix="/documents", tags=["Summarization"])


@router.post(
    "/{document_id}/summarize",
    response_model=SummaryResponse,
    summary="Summarize a document",
    description=(
        "Generates a structured summary with the configured LLM. Small documents "
        "use one call; large documents are chunked and summarised with a "
        "map-reduce strategy. The request body is optional; defaults are "
        "`medium` length and `professional` style. The result is validated "
        "against a schema and stored for later retrieval."
    ),
    responses=error_responses(400, 404, 409, 422, 429, 502, 503, 504),
    dependencies=[Depends(rate_limit("summarize"))],
)
def summarize_document(
    document_id: DocumentIdDep,
    service: DocumentServiceDep,
    options: SummarizationOptions | None = Body(default=None),
) -> SummaryResponse:
    # Sync handler: FastAPI runs it in a worker thread, so blocking LLM calls
    # do not stall the event loop.
    return service.summarize(document_id, options or SummarizationOptions())


@router.get(
    "/{document_id}/summary",
    response_model=SummaryResponse,
    summary="Get the generated summary",
    responses=error_responses(400, 404, 429),
    dependencies=[Depends(rate_limit("default"))],
)
def get_summary(document_id: DocumentIdDep, service: DocumentServiceDep) -> SummaryResponse:
    return service.get_summary(document_id)
