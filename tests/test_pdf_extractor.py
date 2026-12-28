"""Tests for PyMuPDF digital PDF extraction and scanned-PDF OCR fallback."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from app.core.config import Settings
from app.core.exceptions import DocumentProcessingError, OCRUnavailableError
from app.services.ocr_service import OCRResult, OCRService
from app.services.pdf_extractor import PDFExtractorService
from tests.conftest import make_pdf_bytes


def test_digital_pdf_text_extraction(tmp_path: Path, test_settings: Settings) -> None:
    pdf_path = tmp_path / "lab.pdf"
    pdf_path.write_bytes(
        make_pdf_bytes(
            "LABORATORY REPORT",
            [
                "Patient Name: John Smith",
                "Lab ID: LAB-1001",
                "Test Name: Hemoglobin",
                "Test Result: 13.5",
                "Unit: g/dL",
                "Reference Range: 12.0-16.0",
                "Test Date: 2026-10-15",
            ],
        )
    )

    ocr = OCRService(test_settings)
    extractor = PDFExtractorService(test_settings, ocr)
    result = extractor.extract(pdf_path)

    assert result.page_count == 1
    assert result.extraction_source == "pdf_text"
    assert "Hemoglobin" in result.full_text
    assert result.page_extractions[0].page_number == 1


def test_scanned_pdf_triggers_ocr_fallback(tmp_path: Path, test_settings: Settings) -> None:
    pdf_path = tmp_path / "blank_scanned.pdf"
    pdf_path.write_bytes(make_pdf_bytes("", []))

    mock_ocr = MagicMock(spec=OCRService)
    mock_ocr.extract_text_from_bytes.return_value = OCRResult(
        text="LABORATORY REPORT\nPatient Name: Scanned Patient\nLab ID: LAB-9000",
        mean_confidence=88.5,
    )

    extractor = PDFExtractorService(test_settings, mock_ocr)
    result = extractor.extract(pdf_path)

    mock_ocr.extract_text_from_bytes.assert_called_once()
    assert result.extraction_source == "ocr"
    assert "Scanned Patient" in result.full_text
    assert result.page_extractions[0].ocr_mean_confidence == 88.5


def test_scanned_pdf_without_tesseract_raises_cleanly(tmp_path: Path, test_settings: Settings) -> None:
    pdf_path = tmp_path / "blank_scanned.pdf"
    pdf_path.write_bytes(make_pdf_bytes("", []))

    mock_ocr = MagicMock(spec=OCRService)
    mock_ocr.extract_text_from_bytes.side_effect = OCRUnavailableError("Tesseract missing")

    extractor = PDFExtractorService(test_settings, mock_ocr)
    with pytest.raises(OCRUnavailableError):
        extractor.extract(pdf_path)


def test_corrupted_pdf_raises_processing_error(tmp_path: Path, test_settings: Settings) -> None:
    bad_pdf = tmp_path / "corrupt.pdf"
    bad_pdf.write_bytes(b"%PDF-1.4\nnot-a-valid-pdf-stream")

    extractor = PDFExtractorService(test_settings, OCRService(test_settings))
    with pytest.raises(DocumentProcessingError):
        extractor.extract(bad_pdf)
