"""Tests for real JSON and CSV export generation."""

from __future__ import annotations

import json

import pandas as pd

from app.core.config import Settings
from app.services.export_service import ExportService


def _sample_record() -> dict:
    return {
        "document_id": "MED-0001",
        "original_filename": "lab.pdf",
        "document_type": "laboratory_report",
        "processing_status": "COMPLETED",
        "review_status": "NOT_REQUIRED",
        "validation_status": "VALID",
        "extraction_source": "pdf_text",
        "page_count": 1,
        "extracted_data": {
            "patient_name": "John Smith",
            "lab_id": "LAB-5501",
            "test_name": "Hemoglobin",
            "test_result": 13.5,
            "unit": "g/dL",
            "reference_range": "12.0-16.0",
            "test_date": "2026-10-15",
        },
        "original_extracted_data": {"patient_name": "John Smith"},
        "missing_fields": [],
        "missing_optional_fields": [],
        "validation_errors": [],
        "field_confidence": {"patient_name": 0.96, "test_result": 0.95},
        "confidence_levels": {"patient_name": "HIGH", "test_result": "HIGH"},
        "field_evidence": {
            "patient_name": {
                "page_number": 1,
                "source_text": "Patient Name: John Smith",
                "extraction_method": "rule_based",
            }
        },
        "review_required": False,
        "reviewed_by": None,
        "reviewer_notes": None,
        "processed_at": "2026-10-15T10:00:00+00:00",
        "reviewed_at": None,
    }


def test_export_json_creates_valid_file(test_settings: Settings) -> None:
    exporter = ExportService(test_settings)
    path = exporter.export_json(_sample_record())

    assert path.is_file()
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["document_id"] == "MED-0001"
    assert payload["extracted_data"]["test_result"] == 13.5


def test_export_csv_creates_valid_file(test_settings: Settings) -> None:
    exporter = ExportService(test_settings)
    path = exporter.export_csv(_sample_record())

    assert path.is_file()
    df = pd.read_csv(path)
    assert "field_name" in df.columns
    assert "extracted_value" in df.columns
    assert "patient_name" in df["field_name"].values
    assert len(df) == 7
