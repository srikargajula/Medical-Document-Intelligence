"""Safe document upload validation and local storage service."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.core.config import Settings
from app.core.exceptions import DocumentValidationError
from app.core.logging import get_logger
from app.utils.file_utils import ensure_within_directory, sanitize_filename, validate_file_type

logger = get_logger(__name__)


@dataclass(frozen=True)
class StoredDocumentInfo:
    """Metadata describing a validated and persisted upload."""

    document_id: str
    original_filename: str
    stored_filename: str
    file_path: Path
    mime_type: str
    file_size_bytes: int
    file_extension: str


class DocumentLoaderService:
    """Validates uploaded files and stores them safely under the configured directory."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def save_upload(
        self,
        *,
        document_id: str,
        filename: str,
        content_type: str | None,
        file_bytes: bytes,
    ) -> StoredDocumentInfo:
        """Validate and save an uploaded document using a safe generated filename."""
        safe_original = sanitize_filename(filename)

        if len(file_bytes) > self.settings.max_upload_size_bytes:
            raise DocumentValidationError(
                f"File exceeds maximum allowed size of {self.settings.max_upload_size_mb} MB.",
                status_code=413,
            )

        ext, canonical_mime = validate_file_type(safe_original, content_type, file_bytes)

        uploads_dir = self.settings.storage_path / "uploads"
        uploads_dir.mkdir(parents=True, exist_ok=True)

        stored_filename = f"{document_id}{ext}"
        target_path = ensure_within_directory(uploads_dir, uploads_dir / stored_filename)
        target_path.write_bytes(file_bytes)

        logger.info(
            "Stored upload %s (ext=%s, size=%d bytes)",
            document_id,
            ext,
            len(file_bytes),
        )
        return StoredDocumentInfo(
            document_id=document_id,
            original_filename=safe_original,
            stored_filename=stored_filename,
            file_path=target_path,
            mime_type=canonical_mime,
            file_size_bytes=len(file_bytes),
            file_extension=ext,
        )
