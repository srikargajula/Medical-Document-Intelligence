"""Tests for modular structured extraction, normalization, and hallucination guards."""

from __future__ import annotations

from unittest.mock import MagicMock

from app.models.common import DocumentType, PageExtraction
from app.services.extraction_service import ExtractionService
from app.services.llm_service import LLMService


def _page(text: str, page_number: int = 1) -> list[PageExtraction]:
    return [PageExtraction(page_number=page_number, text=text, char_count=len(text))]


def test_extract_laboratory_report_with_combined_unit() -> None:
    text = (
        "LABORATORY REPORT\n"
        "Patient Name: Sofia Alvarez\n"
        "Specimen ID: LAB-5592\n"
        "Analyte: Fasting Glucose\n"
        "Test Result: 108 mg/dL\n"
        "Ref. Range: 70-99\n"
        "Collection Date: October 20, 2026"
    )
    service = ExtractionService()
    result = service.extract(
        document_type=DocumentType.LABORATORY_REPORT,
        full_text=text,
        page_extractions=_page(text),
    )

    assert result.extracted_data["patient_name"] == "Sofia Alvarez"
    assert result.extracted_data["lab_id"] == "LAB-5592"
    assert result.extracted_data["test_name"] == "Fasting Glucose"
    assert result.extracted_data["test_result"] == 108.0
    assert result.extracted_data["unit"] == "mg/dL"
    assert result.extracted_data["test_date"] == "2026-10-20"
    assert result.field_evidence["patient_name"].page_number == 1


def test_extract_never_invents_missing_fields() -> None:
    text = "PATIENT INFORMATION SHEET\nPatient Name: Alex Rivera\nPatient ID: PAT-100"
    service = ExtractionService()
    result = service.extract(
        document_type=DocumentType.PATIENT_INFORMATION,
        full_text=text,
        page_extractions=_page(text),
    )

    assert result.extracted_data["date_of_birth"] is None
    assert result.extracted_data["phone_number"] is None
    assert result.extracted_data["address"] is None


def test_extract_rejects_ungrounded_llm_hallucination() -> None:
    text = "PATIENT INFORMATION SHEET\nPatient Name: Alex Rivera\nPatient ID: PAT-100"
    mock_llm = MagicMock(spec=LLMService)
    mock_llm.is_available = True
    mock_llm.extract_fields.return_value = {
        "date_of_birth": "1990-05-05",  # NOT present in text -> must be rejected!
        "phone_number": None,
    }

    service = ExtractionService(llm_service=mock_llm)
    result = service.extract(
        document_type=DocumentType.PATIENT_INFORMATION,
        full_text=text,
        page_extractions=_page(text),
    )

    assert result.extracted_data["date_of_birth"] is None


def test_extract_insurance_currency_normalization() -> None:
    text = (
        "INSURANCE DOCUMENT\n"
        "Insurance Provider: BlueHorizon Health Plan\n"
        "Member ID: MEM-994102\n"
        "Policy Number: POL-2026-8841\n"
        "Patient Name: Elena Martinez\n"
        "Claim Amount: $1,245.50\n"
        "Service Date: 09/18/2026"
    )
    service = ExtractionService()
    result = service.extract(
        document_type=DocumentType.INSURANCE_DOCUMENT,
        full_text=text,
        page_extractions=_page(text),
    )

    assert result.extracted_data["claim_amount"] == 1245.50
    assert result.extracted_data["service_date"] == "2026-09-18"


def test_extract_inline_pipe_and_ignores_synthetic_footer() -> None:
    text = (
        "CLINICAL ENCOUNTER SUMMARY\n"
        "Patient Name: David Kim | Encounter ID: ENC-9015\n"
        "Provider Name: Dr. Hannah Patel\n"
        "Encounter Date: October 15, 2026\n"
        "Diagnosis: Grade I lateral ankle sprain\n"
        "Clinical Notes: No focal bony tenderness.\n"
        "SYNTHETIC TEST DATA ONLY — Fictional details."
    )
    service = ExtractionService()
    result = service.extract(
        document_type=DocumentType.MEDICAL_ENCOUNTER,
        full_text=text,
        page_extractions=_page(text),
    )

    assert result.extracted_data["patient_name"] == "David Kim"
    assert result.extracted_data["encounter_id"] == "ENC-9015"
    assert result.extracted_data["encounter_date"] == "2026-10-15"
    assert result.extracted_data["clinical_notes"] == "No focal bony tenderness."
