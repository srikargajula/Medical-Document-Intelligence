"""Image preprocessing and Tesseract OCR extraction service."""

from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

from app.core.config import Settings
from app.core.exceptions import DocumentProcessingError, OCRUnavailableError
from app.core.logging import get_logger
from app.utils.text_utils import normalize_text

logger = get_logger(__name__)

try:
    import pytesseract
    from pytesseract import Output as TesseractOutput
except ImportError:  # pragma: no cover - optional runtime safeguard
    pytesseract = None  # type: ignore[assignment]
    TesseractOutput = None  # type: ignore[assignment]


@dataclass(frozen=True)
class OCRResult:
    """Output from running OCR on a single image or rendered PDF page."""

    text: str
    mean_confidence: float | None
    engine_used: str = "tesseract"


class OCRService:
    """Handles Pillow preprocessing and Tesseract OCR execution."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.tesseract_cmd = settings.detect_tesseract_cmd()
        if pytesseract is not None and self.tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = self.tesseract_cmd

    @property
    def is_available(self) -> bool:
        """Return True if both ``pytesseract`` and the Tesseract binary are available."""
        return pytesseract is not None and self.tesseract_cmd is not None

    def preprocess_image(self, image: Image.Image) -> Image.Image:
        """Preprocess an image to improve Tesseract OCR readability.

        Steps:
        1. Convert to grayscale.
        2. Upscale small images so glyph edges remain crisp.
        3. Auto-contrast and lightly boost sharpness.
        4. Apply mild denoise + adaptive-style threshold.
        """
        img = ImageOps.exif_transpose(image)
        gray = img.convert("L")

        # Upscale low-resolution scans to improve character recognition
        width, height = gray.size
        if width < 1400:
            scale = min(2.0, 1400 / max(width, 1))
            new_size = (max(1, int(width * scale)), max(1, int(height * scale)))
            gray = gray.resize(new_size, Image.Resampling.LANCZOS)

        contrasted = ImageOps.autocontrast(gray, cutoff=1)
        sharpened = ImageEnhance.Sharpness(contrasted).enhance(1.5)
        denoised = sharpened.filter(ImageFilter.MedianFilter(size=3))

        # Apply soft binarization threshold based on image mean luminance
        histogram = denoised.histogram()
        total_pixels = sum(histogram) or 1
        weighted_sum = sum(intensity * count for intensity, count in enumerate(histogram))
        mean_val = weighted_sum / total_pixels
        threshold = max(125, min(200, int(mean_val * 0.9)))
        binarized = denoised.point(lambda px: 255 if px > threshold else 0, mode="1")
        return binarized.convert("L")

    def extract_text_from_image(self, image: Image.Image) -> OCRResult:
        """Run Tesseract OCR on a Pillow image and compute mean word confidence."""
        if not self.is_available:
            raise OCRUnavailableError(
                "Tesseract OCR is not installed or not found on PATH. "
                "Install Tesseract OCR and/or set TESSERACT_CMD in your .env file."
            )

        assert pytesseract is not None
        assert TesseractOutput is not None

        processed = self.preprocess_image(image)
        config = "--oem 3 --psm 6"

        try:
            data = pytesseract.image_to_data(
                processed,
                lang=self.settings.ocr_language,
                config=config,
                output_type=TesseractOutput.DICT,
            )
            raw_text = pytesseract.image_to_string(
                processed,
                lang=self.settings.ocr_language,
                config=config,
            )
        except Exception as exc:
            logger.error("Tesseract OCR execution failed: %s", exc)
            raise DocumentProcessingError(f"OCR processing failed: {exc}") from exc

        confidences: list[float] = []
        for conf_val, word in zip(data.get("conf", []), data.get("text", [])):
            if not str(word).strip():
                continue
            try:
                numeric_conf = float(conf_val)
            except (TypeError, ValueError):
                continue
            if numeric_conf >= 0:
                confidences.append(numeric_conf)

        mean_conf = round(sum(confidences) / len(confidences), 2) if confidences else None
        cleaned = normalize_text(raw_text)
        return OCRResult(text=cleaned, mean_confidence=mean_conf)

    def extract_text_from_file(self, file_path: Path) -> OCRResult:
        """Load an image file from disk and extract text using OCR."""
        try:
            with Image.open(file_path) as image:
                image.load()
                return self.extract_text_from_image(image.copy())
        except OCRUnavailableError:
            raise
        except DocumentProcessingError:
            raise
        except Exception as exc:
            raise DocumentProcessingError(
                f"Failed to read image file '{file_path.name}': {exc}"
            ) from exc

    def extract_text_from_bytes(self, image_bytes: bytes) -> OCRResult:
        """Load an image from raw bytes and extract text using OCR."""
        try:
            with Image.open(io.BytesIO(image_bytes)) as image:
                image.load()
                return self.extract_text_from_image(image.copy())
        except OCRUnavailableError:
            raise
        except DocumentProcessingError:
            raise
        except Exception as exc:
            raise DocumentProcessingError(f"Failed to decode image bytes: {exc}") from exc
