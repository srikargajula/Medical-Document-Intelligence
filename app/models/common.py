"""Shared enumerations and metadata models used across the pipeline."""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class DocumentType(str, Enum):
    """Supported document categories."""

    PATIENT_INFORMATION = "patient_information"
    MEDICAL_ENCOUNTER = "medical_encounter"
    LABORATORY_REPORT = "laboratory_report"
    INSURANCE_DOCUMENT = "insurance_document"
    UNKNOWN = "unknown"


class ProcessingStatus(str, Enum):
    """Lifecycle status of a document in the processing pipeline."""

    UPLOADED = "UPLOADED"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    FAILED = "FAILED"


class ReviewStatus(str, Enum):
    """Human review workflow status."""

    NOT_REQUIRED = "NOT_REQUIRED"
    PENDING_REVIEW = "PENDING_REVIEW"
    REVIEWED = "REVIEWED"


class ValidationStatus(str, Enum):
    """Overall Pydantic validation outcome for a document."""

    VALID = "VALID"
    PARTIAL = "PARTIAL"
    INVALID = "INVALID"
    UNKNOWN = "UNKNOWN"


class ConfidenceLevel(str, Enum):
    """Qualitative confidence tier derived from configurable heuristic thresholds."""

    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class PageExtraction(BaseModel):
    """Text extraction result for a single document page."""

    page_number: int = Field(..., ge=1)
    text: str = ""
    char_count: int = Field(default=0, ge=0)
    extraction_method: str = "pdf_text"  # pdf_text | ocr
    ocr_mean_confidence: float | None = Field(default=None, ge=0.0, le=100.0)


class FieldEvidence(BaseModel):
    """Traceable source evidence for an extracted field."""

    page_number: int | None = Field(default=None, ge=1)
    source_text: str | None = None
    extraction_method: str = "rule_based"  # rule_based | llm | human_correction
    raw_value: Any = None


class ValidationErrorDetail(BaseModel):
    """Structured field-level validation or missing-data issue."""

    field: str
    error_type: str  # missing_required | invalid_date | invalid_number | invalid_format | unrecognized_value | extraction_failure
    message: str
    raw_value: Any = None
    severity: str = "error"  # error | warning


def validate_iso_date(value: date | str | None, field_label: str) -> date | None:
    """Validate that a supplied value is a real ISO-8601 date (YYYY-MM-DD)."""
    if value is None:
        return None
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise ValueError(f"{field_label} must be a valid YYYY-MM-DD date, got '{text}'.") from exc
