"""API request and response Pydantic schemas."""

from app.schemas.document import (
    AuditEntryResponse,
    DashboardStatsResponse,
    DocumentDetailResponse,
    DocumentListItem,
    DocumentListResponse,
    DocumentStatusResponse,
    DocumentUploadResponse,
    DocumentValidationResponse,
    HealthResponse,
    ReviewCompleteRequest,
    ReviewCorrectionRequest,
)

__all__ = [
    "AuditEntryResponse",
    "DashboardStatsResponse",
    "DocumentDetailResponse",
    "DocumentListItem",
    "DocumentListResponse",
    "DocumentStatusResponse",
    "DocumentUploadResponse",
    "DocumentValidationResponse",
    "HealthResponse",
    "ReviewCompleteRequest",
    "ReviewCorrectionRequest",
]
