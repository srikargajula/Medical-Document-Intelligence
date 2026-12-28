"""PDF text extraction using PyMuPDF with automatic scanned-page OCR fallback."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.core.config import Settings
from app.core.exceptions import DocumentProcessingError, OCRUnavailableError
from app.core.logging import get_logger
from app.models.common import PageExtraction
from app.services.ocr_service import OCRService
from app.utils.text_utils import normalize_text

logger = get_logger(__name__)

try:
    import pymupdf as fitz  # PyMuPDF >= 1.24 / 2.x canonical import
except ImportError:  # pragma: no cover
    import fitz  # type: ignore[no-redef]


@dataclass(frozen=True)
class DocumentTextResult:
    """Combined extraction output across all pages of a PDF or image."""

    full_text: str
    page_extractions: list[PageExtraction]
    page_count: int
    extraction_source: str  # pdf_text | ocr | hybrid | none
    ocr_warning: str | None = None


class PDFExtractorService:
    """Extracts page-level text from digital PDFs and routes scanned pages to OCR."""

    def __init__(self, settings: Settings, ocr_service: OCRService) -> None:
        self.settings = settings
        self.ocr_service = ocr_service

    def extract(self, file_path: Path) -> DocumentTextResult:
        """Extract text from a PDF or image file while preserving page boundaries."""
        suffix = file_path.suffix.lower()
        if suffix in {".png", ".jpg", ".jpeg"}:
            return self._extract_image_document(file_path)
        if suffix == ".pdf":
            return self._extract_pdf_document(file_path)
        raise DocumentProcessingError(f"Unsupported file type for extraction: '{suffix}'.")

    def _extract_image_document(self, file_path: Path) -> DocumentTextResult:
        ocr_result = self.ocr_service.extract_text_from_file(file_path)
        page = PageExtraction(
            page_number=1,
            text=ocr_result.text,
            char_count=len(ocr_result.text),
            extraction_method="ocr",
            ocr_mean_confidence=ocr_result.mean_confidence,
        )
        return DocumentTextResult(
            full_text=ocr_result.text,
            page_extractions=[page],
            page_count=1,
            extraction_source="ocr" if ocr_result.text else "none",
        )

    def _extract_pdf_document(self, file_path: Path) -> DocumentTextResult:
        try:
            doc = fitz.open(str(file_path))
        except Exception as exc:
            raise DocumentProcessingError(
                f"Corrupted or unreadable PDF '{file_path.name}': {exc}"
            ) from exc

        if doc.page_count == 0:
            doc.close()
            raise DocumentProcessingError(f"PDF '{file_path.name}' contains no pages.")

        pages: list[PageExtraction] = []
        used_pdf_text = False
        used_ocr = False
        ocr_warning: str | None = None

        try:
            for page_idx in range(doc.page_count):
                page = doc.load_page(page_idx)
                extracted = normalize_text(page.get_text("text") or "")

                if len(extracted) >= self.settings.ocr_min_pdf_text_chars:
                    used_pdf_text = True
                    pages.append(
                        PageExtraction(
                            page_number=page_idx + 1,
                            text=extracted,
                            char_count=len(extracted),
                            extraction_method="pdf_text",
                            ocr_mean_confidence=None,
                        )
                    )
                    continue

                # Insufficient embedded text — treat page as scanned and attempt OCR
                logger.info(
                    "Page %d of PDF has only %d chars; attempting OCR fallback.",
                    page_idx + 1,
                    len(extracted),
                )
                try:
                    pix = page.get_pixmap(dpi=self.settings.ocr_dpi, alpha=False)
                    ocr_result = self.ocr_service.extract_text_from_bytes(pix.tobytes("png"))
                    used_ocr = True
                    combined_text = ocr_result.text or extracted
                    pages.append(
                        PageExtraction(
                            page_number=page_idx + 1,
                            text=combined_text,
                            char_count=len(combined_text),
                            extraction_method="ocr" if ocr_result.text else "pdf_text",
                            ocr_mean_confidence=ocr_result.mean_confidence,
                        )
                    )
                except OCRUnavailableError as exc:
                    ocr_warning = exc.message
                    logger.warning("OCR fallback unavailable for page %d: %s", page_idx + 1, exc.message)
                    pages.append(
                        PageExtraction(
                            page_number=page_idx + 1,
                            text=extracted,
                            char_count=len(extracted),
                            extraction_method="pdf_text",
                            ocr_mean_confidence=None,
                        )
                    )
        finally:
            doc.close()

        full_text = "\n\n".join(p.text for p in pages if p.text).strip()
        if used_pdf_text and used_ocr:
            source = "hybrid"
        elif used_ocr:
            source = "ocr"
        elif used_pdf_text or full_text:
            source = "pdf_text"
        else:
            source = "none"

        if not full_text and ocr_warning:
            raise OCRUnavailableError(ocr_warning)

        return DocumentTextResult(
            full_text=full_text,
            page_extractions=pages,
            page_count=len(pages),
            extraction_source=source,
            ocr_warning=ocr_warning,
        )
