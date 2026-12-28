"""Health check endpoint reporting system and dependency readiness."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app import __version__
from app.api.dependencies import get_repository
from app.core.config import Settings, get_settings
from app.database.repository import DocumentRepository
from app.schemas.document import HealthResponse

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse, summary="Application health check")
def health_check(
    settings: Settings = Depends(get_settings),
    repository: DocumentRepository = Depends(get_repository),
) -> HealthResponse:
    """Return runtime status including SQLite, Tesseract OCR, and optional LLM readiness."""
    tesseract_path = settings.detect_tesseract_cmd()
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        version=__version__,
        database_ready=repository.ping(),
        tesseract_available=tesseract_path is not None,
        tesseract_path=tesseract_path,
        llm_configured=settings.llm_is_configured,
        llm_provider=settings.llm_provider,
    )
