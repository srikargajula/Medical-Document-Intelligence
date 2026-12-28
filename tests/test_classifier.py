"""Tests for rule-based and optional LLM document classification."""

from __future__ import annotations

from unittest.mock import MagicMock

from app.models.common import DocumentType
from app.services.document_classifier import DocumentClassifierService
from app.services.llm_service import LLMService


def test_classify_all_supported_categories() -> None:
    classifier = DocumentClassifierService()

    samples = {
        DocumentType.PATIENT_INFORMATION: (
            "PATIENT INFORMATION SHEET\nPatient Name: Jane Doe\nPatient ID: PAT-101\nDate of Birth: 1990-01-01"
        ),
        DocumentType.MEDICAL_ENCOUNTER: (
            "MEDICAL ENCOUNTER REPORT\nEncounter ID: ENC-202\nChief Complaint: Fever\nDiagnosis: Flu\nTreatment Plan: Rest"
        ),
        DocumentType.LABORATORY_REPORT: (
            "LABORATORY REPORT\nLab ID: LAB-303\nTest Name: Glucose\nTest Result: 92\nReference Range: 70-99"
        ),
        DocumentType.INSURANCE_DOCUMENT: (
            "INSURANCE CLAIM DOCUMENT\nInsurance Provider: BlueHorizon\nMember ID: MEM-111\nPolicy Number: POL-222\nClaim Amount: $450"
        ),
    }

    for expected, text in samples.items():
        result = classifier.classify(text)
        assert result.document_type == expected
        assert result.method == "rule_based"
        assert result.confidence >= 0.70


def test_classify_unknown_document() -> None:
    classifier = DocumentClassifierService()
    result = classifier.classify("Weekly grocery shopping list: apples, bread, milk.")
    assert result.document_type == DocumentType.UNKNOWN


def test_classify_uses_llm_when_ambiguous() -> None:
    mock_llm = MagicMock(spec=LLMService)
    mock_llm.classify_document.return_value = (DocumentType.LABORATORY_REPORT, 0.87)
    classifier = DocumentClassifierService(llm_service=mock_llm)

    result = classifier.classify("Short unclear note with minimal keywords.")
    assert result.document_type == DocumentType.LABORATORY_REPORT
    assert result.method == "llm"
    assert result.confidence == 0.87
