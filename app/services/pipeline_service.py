"""End-to-end document processing and human-review orchestration service."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.core.config import Settings
from app.core.exceptions import DocumentProcessingError, OCRUnavailableError
from app.core.logging import get_logger
from app.database.repository import DocumentRepository
from app.models.common import (
    DocumentType,
    FieldEvidence,
    PageExtraction,
    ProcessingStatus,
    ReviewStatus,
)
from app.services.confidence_service import ConfidenceService
from app.services.document_classifier import DocumentClassifierService
from app.services.extraction_service import ExtractionService
from app.services.llm_service import LLMService
from app.services.ocr_service import OCRService
from app.services.pdf_extractor import PDFExtractorService
from app.services.validation_service import ValidationService
from app.utils.text_utils import parse_date_string, parse_numeric_value

logger = get_logger(__name__)

_DATE_FIELDS = {"date_of_birth", "encounter_date", "test_date", "service_date"}
_NUMERIC_FIELDS = {"test_result", "claim_amount"}


class PipelineService:
    """Coordinates text extraction, OCR, classification, extraction, validation, and review."""

    def __init__(self, settings: Settings, repository: DocumentRepository) -> None:
        self.settings = settings
        self.repository = repository
        self.ocr_service = OCRService(settings)
        self.pdf_extractor = PDFExtractorService(settings, self.ocr_service)
        self.llm_service = LLMService(settings)
        self.classifier = DocumentClassifierService(self.llm_service)
        self.extractor = ExtractionService(self.llm_service)
        self.validator = ValidationService()
        self.confidence = ConfidenceService(settings)

    def process_document(self, document_id: str) -> dict[str, Any]:
        """Execute the full intelligence pipeline for an uploaded document."""
        record = self.repository.get_document(document_id)
        file_path = Path(record["file_path"])

        if not file_path.is_file():
            msg = f"Stored file missing for document '{document_id}'."
            logger.error(msg)
            return self.repository.mark_processing_failed(document_id, msg)

        try:
            # Step 1: Extract text via PyMuPDF and/or Tesseract OCR
            text_result = self.pdf_extractor.extract(file_path)
            if not text_result.full_text.strip():
                msg = (
                    text_result.ocr_warning
                    or "No readable text could be extracted from the document."
                )
                return self.repository.mark_processing_failed(document_id, msg)

            # Step 2: Classify document category
            classification = self.classifier.classify(text_result.full_text)

            # Step 3: Extract structured fields with source evidence
            extraction = self.extractor.extract(
                document_type=classification.document_type,
                full_text=text_result.full_text,
                page_extractions=text_result.page_extractions,
            )

            # Step 4: Validate with Pydantic & detect missing fields
            validation = self.validator.validate(
                document_type=classification.document_type,
                extracted_data=extraction.extracted_data,
                normalization_issues=extraction.normalization_issues,
            )

            # Step 5: Compute heuristic confidence scores & review flag
            confidence = self.confidence.evaluate(
                extracted_data=validation.validated_data,
                field_evidence=extraction.field_evidence,
                match_quality=extraction.match_quality,
                validation_result=validation,
                page_extractions=text_result.page_extractions,
                classification_confidence=classification.confidence,
            )

            review_status = (
                ReviewStatus.PENDING_REVIEW.value
                if confidence.review_required
                else ReviewStatus.NOT_REQUIRED.value
            )

            logger.info(
                "Processed %s: type=%s status=%s validation=%s missing=%d",
                document_id,
                classification.document_type.value,
                confidence.recommended_status.value,
                validation.validation_status.value,
                len(validation.missing_fields),
            )

            return self.repository.update_processing_result(
                document_id=document_id,
                page_count=text_result.page_count,
                extraction_source=text_result.extraction_source,
                document_type=classification.document_type.value,
                classification_confidence=classification.confidence,
                classification_method=classification.method,
                processing_status=confidence.recommended_status.value,
                review_status=review_status,
                review_required=confidence.review_required,
                validation_status=validation.validation_status.value,
                raw_text=text_result.full_text,
                page_extractions=[p.model_dump() for p in text_result.page_extractions],
                extracted_data=validation.validated_data,
                field_evidence={k: v.model_dump() for k, v in extraction.field_evidence.items()},
                field_confidence=confidence.field_confidence,
                confidence_levels={k: v.value for k, v in confidence.confidence_levels.items()},
                missing_fields=validation.missing_fields,
                missing_optional_fields=validation.missing_optional_fields,
                validation_errors=[e.model_dump() for e in validation.validation_errors],
                error_message=text_result.ocr_warning,
            )
        except (OCRUnavailableError, DocumentProcessingError) as exc:
            logger.warning("Processing failed for %s: %s", document_id, exc.message)
            return self.repository.mark_processing_failed(document_id, exc.message)
        except Exception as exc:
            logger.exception("Unexpected pipeline error for %s", document_id)
            return self.repository.mark_processing_failed(document_id, f"Unexpected processing error: {exc}")

    def apply_human_review(
        self,
        *,
        document_id: str,
        corrections: dict[str, Any],
        reviewer: str,
        notes: str | None,
        mark_reviewed: bool,
    ) -> dict[str, Any]:
        """Apply human field corrections, re-validate, and record audit trail."""
        record = self.repository.get_document(document_id)
        doc_type = DocumentType(record["document_type"])
        current_data = dict(record.get("extracted_data") or {})
        raw_evidence = record.get("field_evidence") or {}
        field_evidence: dict[str, FieldEvidence] = {
            k: FieldEvidence.model_validate(v) for k, v in raw_evidence.items()
        }
        page_extractions = [
            PageExtraction.model_validate(p) for p in (record.get("page_extractions") or [])
        ]

        normalization_issues: dict[str, str] = {}
        field_changes: list[tuple[str, Any, Any]] = []

        for field_name, raw_new in corrections.items():
            # Treat empty strings as explicit null
            new_val: Any = None if (isinstance(raw_new, str) and raw_new.strip() == "") else raw_new
            old_val = current_data.get(field_name)

            if new_val is not None:
                if field_name in _DATE_FIELDS:
                    normalized, is_valid, err = parse_date_string(str(new_val))
                    new_val = normalized
                    if not is_valid and err:
                        normalization_issues[field_name] = err
                elif field_name in _NUMERIC_FIELDS:
                    numeric, is_valid, err = parse_numeric_value(new_val)
                    if is_valid and numeric is not None:
                        new_val = numeric
                    elif err:
                        normalization_issues[field_name] = err

            if str(old_val) != str(new_val):
                field_changes.append((field_name, old_val, new_val))
                current_data[field_name] = new_val
                existing_ev = field_evidence.get(field_name)
                field_evidence[field_name] = FieldEvidence(
                    page_number=existing_ev.page_number if existing_ev else None,
                    source_text=existing_ev.source_text if existing_ev else "Manual reviewer entry",
                    extraction_method="human_correction",
                    raw_value=raw_new,
                )

        # Re-validate updated data with Pydantic
        validation = self.validator.validate(
            document_type=doc_type,
            extracted_data=current_data,
            normalization_issues=normalization_issues,
        )

        # Recompute confidence scores
        confidence = self.confidence.evaluate(
            extracted_data=validation.validated_data,
            field_evidence=field_evidence,
            match_quality={k: 0.90 for k in validation.validated_data},
            validation_result=validation,
            page_extractions=page_extractions,
            classification_confidence=record.get("classification_confidence") or 0.90,
        )

        if mark_reviewed:
            new_review_status = ReviewStatus.REVIEWED.value
            new_review_required = False
            # Do not silently mark COMPLETED if critical required fields or validation errors remain
            if validation.missing_fields or validation.validation_errors:
                new_processing_status = ProcessingStatus.NEEDS_REVIEW.value
            else:
                new_processing_status = ProcessingStatus.COMPLETED.value
        else:
            new_review_required = confidence.review_required
            new_review_status = (
                ReviewStatus.PENDING_REVIEW.value
                if new_review_required
                else ReviewStatus.NOT_REQUIRED.value
            )
            new_processing_status = confidence.recommended_status.value

        return self.repository.apply_review_corrections(
            document_id=document_id,
            updated_extracted_data=validation.validated_data,
            field_changes=field_changes,
            field_evidence={k: v.model_dump() for k, v in field_evidence.items()},
            field_confidence=confidence.field_confidence,
            confidence_levels={k: v.value for k, v in confidence.confidence_levels.items()},
            missing_fields=validation.missing_fields,
            missing_optional_fields=validation.missing_optional_fields,
            validation_errors=[e.model_dump() for e in validation.validation_errors],
            validation_status=validation.validation_status.value,
            processing_status=new_processing_status,
            review_status=new_review_status,
            review_required=new_review_required,
            reviewer=reviewer,
            notes=notes,
            mark_reviewed=mark_reviewed,
        )
