"""FastAPI request and response schemas for document intelligence endpoints."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.models.common import (
    ConfidenceLevel,
    DocumentType,
    FieldEvidence,
    PageExtraction,
    ProcessingStatus,
    ReviewStatus,
    ValidationErrorDetail,
    ValidationStatus,
)


class HealthResponse(BaseModel):
    """Health check response describing runtime capability status."""

    status: str = "ok"
    app_name: str
    version: str
    database_ready: bool
    tesseract_available: bool
    tesseract_path: str | None = None
    llm_configured: bool
    llm_provider: str


class DocumentUploadResponse(BaseModel):
    """Response returned after uploading a document."""

    document_id: str
    filename: str
    mime_type: str
    file_size_bytes: int
    processing_status: ProcessingStatus
    created_at: str
    message: str = "Document uploaded successfully."


class DocumentStatusResponse(BaseModel):
    """Lightweight processing and review status response."""

    document_id: str
    document_type: DocumentType
    processing_status: ProcessingStatus
    review_status: ReviewStatus
    review_required: bool
    validation_status: ValidationStatus
    error_message: str | None = None
    processed_at: str | None = None
    reviewed_at: str | None = None


class DocumentValidationResponse(BaseModel):
    """Validation report for a processed document."""

    document_id: str
    document_type: DocumentType
    validation_status: ValidationStatus
    missing_fields: list[str] = Field(default_factory=list)
    missing_optional_fields: list[str] = Field(default_factory=list)
    validation_errors: list[ValidationErrorDetail] = Field(default_factory=list)
    field_confidence: dict[str, float] = Field(default_factory=dict)
    confidence_levels: dict[str, ConfidenceLevel] = Field(default_factory=dict)
    review_required: bool = False


class DocumentListItem(BaseModel):
    """Compact document metadata row for list views."""

    document_id: str
    original_filename: str
    document_type: DocumentType
    processing_status: ProcessingStatus
    review_status: ReviewStatus
    review_required: bool
    validation_status: ValidationStatus
    extraction_source: str | None = None
    page_count: int | None = None
    missing_field_count: int = 0
    validation_error_count: int = 0
    created_at: str
    processed_at: str | None = None


class DocumentListResponse(BaseModel):
    """Paginated/filtered list of documents."""

    total: int
    documents: list[DocumentListItem]


class DocumentDetailResponse(BaseModel):
    """Full structured extraction, validation, evidence, and review record."""

    document_id: str
    original_filename: str
    mime_type: str
    file_size_bytes: int
    page_count: int | None = None
    extraction_source: str | None = None
    document_type: DocumentType
    classification_confidence: float | None = None
    classification_method: str | None = None
    processing_status: ProcessingStatus
    review_status: ReviewStatus
    review_required: bool
    validation_status: ValidationStatus
    extracted_data: dict[str, Any] = Field(default_factory=dict)
    original_extracted_data: dict[str, Any] = Field(default_factory=dict)
    missing_fields: list[str] = Field(default_factory=list)
    missing_optional_fields: list[str] = Field(default_factory=list)
    validation_errors: list[ValidationErrorDetail] = Field(default_factory=list)
    field_confidence: dict[str, float] = Field(default_factory=dict)
    confidence_levels: dict[str, ConfidenceLevel] = Field(default_factory=dict)
    field_evidence: dict[str, FieldEvidence] = Field(default_factory=dict)
    page_extractions: list[PageExtraction] = Field(default_factory=list)
    raw_text: str | None = None
    error_message: str | None = None
    reviewer_notes: str | None = None
    reviewed_by: str | None = None
    created_at: str
    processed_at: str | None = None
    reviewed_at: str | None = None
    updated_at: str


class ReviewCorrectionRequest(BaseModel):
    """Payload to apply human corrections to extracted fields."""

    corrections: dict[str, Any] = Field(
        default_factory=dict,
        description="Map of field names to corrected values.",
    )
    reviewer: str = Field(default="human_reviewer", min_length=1, max_length=100)
    notes: str | None = Field(default=None, max_length=1000)
    mark_reviewed: bool = False


class ReviewCompleteRequest(BaseModel):
    """Payload to mark a document as reviewed without changing field values."""

    reviewer: str = Field(default="human_reviewer", min_length=1, max_length=100)
    notes: str | None = Field(default=None, max_length=1000)


class AuditEntryResponse(BaseModel):
    """Single audit trail event for human corrections or review actions."""

    id: int
    document_id: str
    action: str
    field_name: str | None = None
    old_value: str | None = None
    new_value: str | None = None
    reviewer: str | None = None
    notes: str | None = None
    created_at: str


class DashboardStatsResponse(BaseModel):
    """Aggregate KPI counts for the dashboard overview."""

    total_documents: int
    completed_documents: int
    needs_review_documents: int
    failed_documents: int
    uploaded_documents: int
    reviewed_documents: int
    by_document_type: dict[str, int]
