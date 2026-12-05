from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.api.dependencies import DocumentIdDep, DocumentServiceDep, SettingsDep, rate_limit
from app.api.responses import error_responses
from app.models.schemas import DocumentMetadata

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post(
    "/upload",
    response_model=DocumentMetadata,
    status_code=201,
    summary="Upload a document",
    description=(
        "Upload a PDF, DOCX, TXT or Markdown file. The file is validated "
        "(extension, declared MIME type, magic bytes, size), its text is "
        "extracted, and metadata is returned. Use the returned `document_id` "
        "to request a summary."
    ),
    responses=error_responses(400, 413, 415, 422, 429),
    dependencies=[Depends(rate_limit("default"))],
)
async def upload_document(
    file: Annotated[UploadFile, File(description="The document to upload.")],
    service: DocumentServiceDep,
    settings: SettingsDep,
) -> DocumentMetadata:
    # Read at most limit+1 bytes so oversized uploads are rejected without buffering them.
    content = await file.read(settings.max_upload_bytes + 1)
    record = await run_in_threadpool(service.upload, file.filename, file.content_type, content)
    return DocumentMetadata.model_validate(record)


@router.get(
    "/{document_id}",
    response_model=DocumentMetadata,
    summary="Get document metadata and status",
    responses=error_responses(400, 404, 429),
    dependencies=[Depends(rate_limit("default"))],
)
def get_document(document_id: DocumentIdDep, service: DocumentServiceDep) -> DocumentMetadata:
    return DocumentMetadata.model_validate(service.get(document_id))
