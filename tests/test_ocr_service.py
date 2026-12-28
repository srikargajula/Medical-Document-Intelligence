"""Tests for image preprocessing and Tesseract OCR wrapper behavior."""

from __future__ import annotations

from unittest.mock import patch

import pytest
from PIL import Image

from app.core.config import Settings
from app.core.exceptions import OCRUnavailableError
from app.services.ocr_service import OCRService


def test_preprocess_image_converts_and_upscales(test_settings: Settings) -> None:
    ocr = OCRService(test_settings)
    small_rgb = Image.new("RGB", (500, 300), color=(240, 240, 240))
    processed = ocr.preprocess_image(small_rgb)

    assert processed.mode == "L"
    assert processed.size[0] >= 900


def test_ocr_extract_uses_tesseract_and_computes_confidence(test_settings: Settings) -> None:
    ocr = OCRService(test_settings)
    ocr.tesseract_cmd = "/mock/tesseract"

    fake_data = {
        "text": ["Patient", "Name:", "Alice", ""],
        "conf": ["95", "90", "88", "-1"],
    }
    with (
        patch("app.services.ocr_service.pytesseract.image_to_data", return_value=fake_data),
        patch(
            "app.services.ocr_service.pytesseract.image_to_string",
            return_value="Patient Name: Alice",
        ),
    ):
        result = ocr.extract_text_from_image(Image.new("RGB", (400, 200), color="white"))

    assert result.text == "Patient Name: Alice"
    assert result.mean_confidence == pytest.approx(91.0, abs=0.1)


def test_ocr_unavailable_raises_error(test_settings: Settings) -> None:
    ocr = OCRService(test_settings)
    ocr.tesseract_cmd = None
    with pytest.raises(OCRUnavailableError):
        ocr.extract_text_from_image(Image.new("RGB", (200, 100), color="white"))
