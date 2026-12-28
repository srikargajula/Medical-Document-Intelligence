"""Tests for heuristic confidence scoring and review threshold handling."""

from __future__ import annotations

from app.core.config import Settings
from app.models.common import (
    ConfidenceLevel,
    DocumentType,
    FieldEvidence,
    PageExtraction,
    ProcessingStatus,
)
from app.services.confidence_service import ConfidenceService
from app.services.validation_service import ValidationService


def test_high_confidence_clean_document_is_completed(test_settings: Settings) -> None:
    validator = ValidationService()
    scorer = ConfidenceService(test_settings)
    data = {
        "patient_name": "John Smith",
        "lab_id": "LAB-5501",
        "test_name": "Hemoglobin",
        "test_result": 13.5,
        "reference_range": "12.0-16.0",
        "unit": "g/dL",
        "test_date": "2026-10-15",
    }
    val = validator.validate(document_type=DocumentType.LABORATORY_REPORT, extracted_data=data)
    evidence = {
        k: FieldEvidence(page_number=1, source_text=f"{k}: {v}", extraction_method="rule_based", raw_value=v)
        for k, v in data.items()
    }
    pages = [PageExtraction(page_number=1, text="lab", char_count=100, extraction_method="pdf_text")]
    assessment = scorer.evaluate(
        extracted_data=val.validated_data,
        field_evidence=evidence,
        match_quality={k: 0.96 for k in data},
        validation_result=val,
        page_extractions=pages,
        classification_confidence=0.95,
    )

    assert assessment.recommended_status == ProcessingStatus.COMPLETED
    assert assessment.review_required is False
    assert all(level == ConfidenceLevel.HIGH for level in assessment.confidence_levels.values())


def test_missing_required_field_forces_needs_review(test_settings: Settings) -> None:
    validator = ValidationService()
    scorer = ConfidenceService(test_settings)
    data = {
        "patient_name": "John Smith",
        "lab_id": None,
        "test_name": "Hemoglobin",
        "test_result": 13.5,
        "reference_range": "12.0-16.0",
        "unit": "g/dL",
        "test_date": "2026-10-15",
    }
    val = validator.validate(document_type=DocumentType.LABORATORY_REPORT, extracted_data=data)
    assessment = scorer.evaluate(
        extracted_data=val.validated_data,
        field_evidence={},
        match_quality={},
        validation_result=val,
        page_extractions=[PageExtraction(page_number=1, text="x", char_count=10)],
        classification_confidence=0.95,
    )

    assert assessment.review_required is True
    assert assessment.recommended_status == ProcessingStatus.NEEDS_REVIEW


def test_invalid_field_capped_below_manual_review_threshold(test_settings: Settings) -> None:
    validator = ValidationService()
    scorer = ConfidenceService(test_settings)
    data = {
        "patient_name": "John Smith",
        "lab_id": "LAB-5501",
        "test_name": "TSH",
        "test_result": "BAD",
        "reference_range": "0.4-4.0",
        "unit": "mIU/L",
        "test_date": "2026-10-15",
    }
    val = validator.validate(document_type=DocumentType.LABORATORY_REPORT, extracted_data=data)
    assessment = scorer.evaluate(
        extracted_data=val.validated_data,
        field_evidence={},
        match_quality={},
        validation_result=val,
        page_extractions=[PageExtraction(page_number=1, text="x", char_count=10)],
        classification_confidence=0.95,
    )

    assert assessment.field_confidence["test_result"] < 0.60
    assert assessment.confidence_levels["test_result"] == ConfidenceLevel.LOW
    assert assessment.review_required is True
