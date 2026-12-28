"""Tests for Pydantic schema validation and missing-field detection."""

from __future__ import annotations

from app.models.common import DocumentType, ValidationStatus
from app.services.validation_service import ValidationService


def test_valid_laboratory_report_passes() -> None:
    validator = ValidationService()
    result = validator.validate(
        document_type=DocumentType.LABORATORY_REPORT,
        extracted_data={
            "patient_name": "John Smith",
            "lab_id": "LAB-5501",
            "test_name": "Hemoglobin",
            "test_result": 13.5,
            "reference_range": "12.0-16.0",
            "unit": "g/dL",
            "test_date": "2026-10-15",
        },
    )

    assert result.validation_status == ValidationStatus.VALID
    assert result.missing_fields == []
    assert result.validation_errors == []


def test_missing_required_fields_detected_explicitly() -> None:
    validator = ValidationService()
    result = validator.validate(
        document_type=DocumentType.PATIENT_INFORMATION,
        extracted_data={
            "patient_name": "Marcus Holloway",
            "patient_id": "PAT-3092",
            "date_of_birth": None,
            "gender": "Male",
            "phone_number": None,
            "address": None,
        },
    )

    assert result.validation_status == ValidationStatus.PARTIAL
    assert result.missing_fields == ["date_of_birth"]
    assert set(result.missing_optional_fields) == {"phone_number", "address"}
    assert any(e.error_type == "missing_required" and e.field == "date_of_birth" for e in result.validation_errors)


def test_invalid_date_and_non_numeric_result_flagged() -> None:
    validator = ValidationService()
    result = validator.validate(
        document_type=DocumentType.LABORATORY_REPORT,
        extracted_data={
            "patient_name": "Owen Harper",
            "lab_id": "LAB-6104",
            "test_name": "TSH",
            "test_result": "PENDING",
            "reference_range": "0.4-4.0",
            "unit": "mIU/L",
            "test_date": "2026-13-45",
        },
    )

    assert result.validation_status == ValidationStatus.INVALID
    assert "test_result" in result.invalid_fields
    assert "test_date" in result.invalid_fields
    error_types = {e.field: e.error_type for e in result.validation_errors}
    assert error_types["test_result"] == "invalid_number"
    assert error_types["test_date"] == "invalid_date"


def test_unrecognized_gender_flagged() -> None:
    validator = ValidationService()
    result = validator.validate(
        document_type=DocumentType.PATIENT_INFORMATION,
        extracted_data={
            "patient_name": "Test User",
            "patient_id": "PAT-101",
            "date_of_birth": "1990-01-01",
            "gender": "InvalidValueXYZ",
            "phone_number": "555-123-4567",
            "address": "123 Main St",
        },
    )

    assert result.validation_status == ValidationStatus.INVALID
    assert "gender" in result.invalid_fields
