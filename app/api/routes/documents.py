"""REST endpoints for document upload, processing, validation, review, and export."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse

from app.api.dependencies import (
    get_document_loader,
    get_export_service,
    get_pipeline_service,
    get_repository,
)
from app.core.exceptions import AppError
from app.database.repository import DocumentRepository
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
from app.schemas.document import (
    AuditEntryResponse,
    DashboardStatsResponse,
    DocumentDetailResponse,
    DocumentListItem,
    DocumentListResponse,
    DocumentStatusResponse,
    DocumentUploadResponse,
    DocumentValidationResponse,
    ReviewCompleteRequest,
    ReviewCorrectionRequest,
)
from app.services.document_loader import DocumentLoaderService
from app.services.export_service import ExportService
from app.services.pipeline_service import PipelineService

router = APIRouter(prefix="/documents", tags=["Documents"])


def _to_detail_response(record: dict) -> DocumentDetailResponse:
    return DocumentDetailResponse(
        document_id=record["document_id"],
        original_filename=record["original_filename"],
        mime_type=record["mime_type"],
        file_size_bytes=record["file_size_bytes"],
        page_count=record.get("page_count"),
        extraction_source=record.get("extraction_source"),
        document_type=DocumentType(record.get("document_type", "unknown")),
        classification_confidence=record.get("classification_confidence"),
        classification_method=record.get("classification_method"),
        processing_status=ProcessingStatus(record["processing_status"]),
        review_status=ReviewStatus(record["review_status"]),
        review_required=bool(record["review_required"]),
        validation_status=ValidationStatus(record["validation_status"]),
        extracted_data=record.get("extracted_data") or {},
        original_extracted_data=record.get("original_extracted_data") or {},
        missing_fields=record.get("missing_fields") or [],
        missing_optional_fields=record.get("missing_optional_fields") or [],
        validation_errors=[
            ValidationErrorDetail.model_validate(e) for e in (record.get("validation_errors") or [])
        ],
        field_confidence=record.get("field_confidence") or {},
        confidence_levels={
            k: ConfidenceLevel(v) for k, v in (record.get("confidence_levels") or {}).items()
        },
        field_evidence={
            k: FieldEvidence.model_validate(v) for k, v in (record.get("field_evidence") or {}).items()
        },
        page_extractions=[
            PageExtraction.model_validate(p) for p in (record.get("page_extractions") or [])
        ],
        raw_text=record.get("raw_text"),
        error_message=record.get("error_message"),
        reviewer_notes=record.get("reviewer_notes"),
        reviewed_by=record.get("reviewed_by"),
        created_at=record["created_at"],
        processed_at=record.get("processed_at"),
        reviewed_at=record.get("reviewed_at"),
        updated_at=record["updated_at"],
    )


@router.post(
    "/upload",
    response_model=DocumentUploadResponse,
    status_code=201,
    summary="Upload a PDF, PNG, or JPG document",
)
async def upload_document(
    file: UploadFile = File(...),
    auto_process: bool = Query(default=False, description="Immediately run extraction pipeline."),
    repository: DocumentRepository = Depends(get_repository),
    loader: DocumentLoaderService = Depends(get_document_loader),
    pipeline: PipelineService = Depends(get_pipeline_service),
) -> DocumentUploadResponse:
    """Validate and store an uploaded medical or insurance document."""
    try:
        file_bytes = await file.read()
        document_id = repository.generate_next_document_id()
        stored = loader.save_upload(
            document_id=document_id,
            filename=file.filename or "",
            content_type=file.content_type,
            file_bytes=file_bytes,
        )
        record = repository.create_document(
            document_id=stored.document_id,
            original_filename=stored.original_filename,
            stored_filename=stored.stored_filename,
            file_path=str(stored.file_path),
            mime_type=stored.mime_type,
            file_size_bytes=stored.file_size_bytes,
            file_extension=stored.file_extension,
        )

        message = "Document uploaded successfully."
        if auto_process:
            record = pipeline.process_document(document_id)
            message = f"Document uploaded and processed (status: {record['processing_status']})."

        return DocumentUploadResponse(
            document_id=record["document_id"],
            filename=record["original_filename"],
            mime_type=record["mime_type"],
            file_size_bytes=record["file_size_bytes"],
            processing_status=ProcessingStatus(record["processing_status"]),
            created_at=record["created_at"],
            message=message,
        )
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get(
    "/stats/summary",
    response_model=DashboardStatsResponse,
    summary="Retrieve aggregate processing statistics",
)
def get_dashboard_stats(
    repository: DocumentRepository = Depends(get_repository),
) -> DashboardStatsResponse:
    """Return KPI counts across all stored documents."""
    stats = repository.get_dashboard_stats()
    return DashboardStatsResponse(**stats)


@router.get("", response_model=DocumentListResponse, summary="List uploaded and processed documents")
def list_documents(
    status: ProcessingStatus | None = Query(default=None),
    document_type: DocumentType | None = Query(default=None),
    review_required: bool | None = Query(default=None),
    repository: DocumentRepository = Depends(get_repository),
) -> DocumentListResponse:
    """List documents with optional status, category, and review filters."""
    records = repository.list_documents(
        processing_status=status.value if status else None,
        document_type=document_type.value if document_type else None,
        review_required=review_required,
    )
    items = [
        DocumentListItem(
            document_id=r["document_id"],
            original_filename=r["original_filename"],
            document_type=DocumentType(r.get("document_type", "unknown")),
            processing_status=ProcessingStatus(r["processing_status"]),
            review_status=ReviewStatus(r["review_status"]),
            review_required=bool(r["review_required"]),
            validation_status=ValidationStatus(r["validation_status"]),
            extraction_source=r.get("extraction_source"),
            page_count=r.get("page_count"),
            missing_field_count=len(r.get("missing_fields") or []),
            validation_error_count=len(r.get("validation_errors") or []),
            created_at=r["created_at"],
            processed_at=r.get("processed_at"),
        )
        for r in records
    ]
    return DocumentListResponse(total=len(items), documents=items)


@router.post(
    "/{document_id}/process",
    response_model=DocumentDetailResponse,
    summary="Process an uploaded document through the extraction pipeline",
)
def process_document(
    document_id: str,
    pipeline: PipelineService = Depends(get_pipeline_service),
) -> DocumentDetailResponse:
    """Run PDF/OCR text extraction, classification, extraction, validation, and scoring."""
    try:
        record = pipeline.process_document(document_id)
        return _to_detail_response(record)
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get(
    "/{document_id}",
    response_model=DocumentDetailResponse,
    summary="Retrieve extracted document details",
)
def get_document(
    document_id: str,
    repository: DocumentRepository = Depends(get_repository),
) -> DocumentDetailResponse:
    """Return full extracted fields, evidence, confidence scores, and review state."""
    try:
        record = repository.get_document(document_id)
        return _to_detail_response(record)
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get(
    "/{document_id}/status",
    response_model=DocumentStatusResponse,
    summary="Retrieve document processing and review status",
)
def get_document_status(
    document_id: str,
    repository: DocumentRepository = Depends(get_repository),
) -> DocumentStatusResponse:
    """Return lightweight processing and human-review status metadata."""
    try:
        record = repository.get_document(document_id)
        return DocumentStatusResponse(
            document_id=record["document_id"],
            document_type=DocumentType(record.get("document_type", "unknown")),
            processing_status=ProcessingStatus(record["processing_status"]),
            review_status=ReviewStatus(record["review_status"]),
            review_required=bool(record["review_required"]),
            validation_status=ValidationStatus(record["validation_status"]),
            error_message=record.get("error_message"),
            processed_at=record.get("processed_at"),
            reviewed_at=record.get("reviewed_at"),
        )
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get(
    "/{document_id}/validation",
    response_model=DocumentValidationResponse,
    summary="Retrieve document validation results",
)
def get_document_validation(
    document_id: str,
    repository: DocumentRepository = Depends(get_repository),
) -> DocumentValidationResponse:
    """Return missing fields, validation errors, and heuristic confidence scores."""
    try:
        record = repository.get_document(document_id)
        return DocumentValidationResponse(
            document_id=record["document_id"],
            document_type=DocumentType(record.get("document_type", "unknown")),
            validation_status=ValidationStatus(record["validation_status"]),
            missing_fields=record.get("missing_fields") or [],
            missing_optional_fields=record.get("missing_optional_fields") or [],
            validation_errors=[
                ValidationErrorDetail.model_validate(e)
                for e in (record.get("validation_errors") or [])
            ],
            field_confidence=record.get("field_confidence") or {},
            confidence_levels={
                k: ConfidenceLevel(v) for k, v in (record.get("confidence_levels") or {}).items()
            },
            review_required=bool(record["review_required"]),
        )
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.patch(
    "/{document_id}/review",
    response_model=DocumentDetailResponse,
    summary="Submit human field corrections and optionally mark reviewed",
)
def submit_review_corrections(
    document_id: str,
    payload: ReviewCorrectionRequest,
    pipeline: PipelineService = Depends(get_pipeline_service),
) -> DocumentDetailResponse:
    """Apply reviewer corrections while preserving original extracted values and audit history."""
    try:
        record = pipeline.apply_human_review(
            document_id=document_id,
            corrections=payload.corrections,
            reviewer=payload.reviewer,
            notes=payload.notes,
            mark_reviewed=payload.mark_reviewed,
        )
        return _to_detail_response(record)
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post(
    "/{document_id}/review/complete",
    response_model=DocumentDetailResponse,
    summary="Mark a document as reviewed",
)
def complete_review(
    document_id: str,
    payload: ReviewCompleteRequest,
    pipeline: PipelineService = Depends(get_pipeline_service),
) -> DocumentDetailResponse:
    """Record reviewer sign-off for a document in the audit history."""
    try:
        record = pipeline.apply_human_review(
            document_id=document_id,
            corrections={},
            reviewer=payload.reviewer,
            notes=payload.notes,
            mark_reviewed=True,
        )
        return _to_detail_response(record)
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get(
    "/{document_id}/audit",
    response_model=list[AuditEntryResponse],
    summary="Retrieve human review audit history",
)
def get_document_audit(
    document_id: str,
    repository: DocumentRepository = Depends(get_repository),
) -> list[AuditEntryResponse]:
    """Return every logged field correction and review sign-off event."""
    try:
        entries = repository.get_audit_log(document_id)
        return [AuditEntryResponse(**entry) for entry in entries]
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get(
    "/{document_id}/export/json",
    summary="Download structured JSON export",
)
def export_document_json(
    document_id: str,
    repository: DocumentRepository = Depends(get_repository),
    exporter: ExportService = Depends(get_export_service),
) -> FileResponse:
    """Generate and return a downloadable JSON file for the document."""
    try:
        record = repository.get_document(document_id)
        output_path = exporter.export_json(record)
        return FileResponse(
            path=str(output_path),
            media_type="application/json",
            filename=f"{document_id}.json",
        )
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get(
    "/{document_id}/export/csv",
    summary="Download extracted data as CSV",
)
def export_document_csv(
    document_id: str,
    repository: DocumentRepository = Depends(get_repository),
    exporter: ExportService = Depends(get_export_service),
) -> FileResponse:
    """Generate and return a downloadable CSV file for the document."""
    try:
        record = repository.get_document(document_id)
        output_path = exporter.export_csv(record)
        return FileResponse(
            path=str(output_path),
            media_type="text/csv",
            filename=f"{document_id}.csv",
        )
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
