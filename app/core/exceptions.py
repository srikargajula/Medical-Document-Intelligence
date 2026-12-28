"""Custom domain exceptions for predictable API error handling."""

from __future__ import annotations


class AppError(Exception):
    """Base application exception with HTTP status metadata."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class DocumentValidationError(AppError):
    """Raised when an uploaded file fails extension, MIME, size, or safety checks."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message=message, status_code=status_code)


class DocumentNotFoundError(AppError):
    """Raised when a document ID does not exist in storage or SQLite."""

    def __init__(self, document_id: str) -> None:
        super().__init__(
            message=f"Document '{document_id}' was not found.",
            status_code=404,
        )


class DocumentProcessingError(AppError):
    """Raised when PDF extraction, OCR, or structured processing fails fatally."""

    def __init__(self, message: str, status_code: int = 422) -> None:
        super().__init__(message=message, status_code=status_code)


class OCRUnavailableError(AppError):
    """Raised when OCR is required but Tesseract is not installed or accessible."""

    def __init__(self, message: str) -> None:
        super().__init__(message=message, status_code=503)


class ExportError(AppError):
    """Raised when generating a JSON or CSV export fails."""

    def __init__(self, message: str, status_code: int = 500) -> None:
        super().__init__(message=message, status_code=status_code)
