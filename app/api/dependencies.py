"""FastAPI dependency providers built around injectable application settings."""

from __future__ import annotations

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.database.repository import DocumentRepository
from app.services.document_loader import DocumentLoaderService
from app.services.export_service import ExportService
from app.services.pipeline_service import PipelineService


def get_repository(settings: Settings = Depends(get_settings)) -> DocumentRepository:
    """Provide SQLite repository bound to configured database path."""
    return DocumentRepository(settings.db_path)


def get_document_loader(settings: Settings = Depends(get_settings)) -> DocumentLoaderService:
    """Provide document upload validation and storage service."""
    return DocumentLoaderService(settings)


def get_pipeline_service(
    settings: Settings = Depends(get_settings),
    repository: DocumentRepository = Depends(get_repository),
) -> PipelineService:
    """Provide document processing pipeline service."""
    return PipelineService(settings, repository)


def get_export_service(settings: Settings = Depends(get_settings)) -> ExportService:
    """Provide JSON and CSV export service."""
    return ExportService(settings)
