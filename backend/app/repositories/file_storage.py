"""Local-disk storage for original uploads (swap for S3/GCS in production)."""

import os
from pathlib import Path
from uuid import UUID

from app.core.errors import StorageError
from app.models.schemas import DocumentType

_EXTENSIONS: dict[DocumentType, str] = {
    DocumentType.PDF: ".pdf",
    DocumentType.DOCX: ".docx",
    DocumentType.TXT: ".txt",
    DocumentType.MARKDOWN: ".md",
}
_OWNER_READ_WRITE = 0o600


class LocalFileStorage:
    """Files are named ``<uuid><ext>``; user-supplied names never touch the disk path."""

    def __init__(self, base_dir: Path) -> None:
        self._base = base_dir.resolve()
        self._base.mkdir(parents=True, exist_ok=True)

    def save(self, document_id: UUID, file_type: DocumentType, content: bytes) -> None:
        path = (self._base / f"{document_id}{_EXTENSIONS[file_type]}").resolve()
        if path.parent != self._base:  # defence in depth against path traversal
            raise StorageError()
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, _OWNER_READ_WRITE)
            with os.fdopen(fd, "wb") as handle:
                handle.write(content)
        except OSError:
            raise StorageError() from None
