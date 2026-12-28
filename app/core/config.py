"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
import shutil
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]

COMMON_TESSERACT_PATHS = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
    "/usr/bin/tesseract",
    "/usr/local/bin/tesseract",
    "/opt/homebrew/bin/tesseract",
)


class Settings(BaseSettings):
    """Runtime settings for Medical Document Intelligence."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "Medical Document Intelligence"
    app_env: str = "development"
    log_level: str = "INFO"
    max_upload_size_mb: int = Field(default=15, ge=1, le=200)

    # Directories & storage
    storage_dir: str = "storage"
    export_dir: str = "exports"
    database_path: str = "storage/medical_intelligence.db"

    # OCR
    tesseract_cmd: str = ""
    ocr_dpi: int = Field(default=250, ge=72, le=600)
    ocr_min_pdf_text_chars: int = Field(default=80, ge=1, le=2000)
    ocr_language: str = "eng"

    # Confidence scoring thresholds (heuristic, NOT calibrated probabilities)
    confidence_high_threshold: float = Field(default=0.85, ge=0.0, le=1.0)
    confidence_medium_threshold: float = Field(default=0.60, ge=0.0, le=1.0)

    # Optional LLM configuration
    llm_provider: Literal["none", "openai", "azure_openai"] = "none"
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    llm_timeout_seconds: int = Field(default=30, ge=5, le=120)
    llm_enable_classification: bool = False
    llm_enable_extraction: bool = False

    # Azure OpenAI settings
    azure_openai_endpoint: str = ""
    azure_openai_deployment: str = ""
    azure_openai_api_version: str = "2024-08-01-preview"

    # Dashboard
    backend_api_url: str = "http://127.0.0.1:8000"

    def resolve_path(self, raw_path: str) -> Path:
        """Resolve a configured path relative to the project root."""
        candidate = Path(raw_path)
        return candidate if candidate.is_absolute() else (PROJECT_ROOT / candidate)

    @property
    def storage_path(self) -> Path:
        """Absolute path to the upload storage directory."""
        path = self.resolve_path(self.storage_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def export_path(self) -> Path:
        """Absolute path to the export output directory."""
        path = self.resolve_path(self.export_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def db_path(self) -> Path:
        """Absolute path to the SQLite database file."""
        path = self.resolve_path(self.database_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def max_upload_size_bytes(self) -> int:
        """Maximum allowed upload size in bytes."""
        return self.max_upload_size_mb * 1024 * 1024

    def detect_tesseract_cmd(self) -> str | None:
        """Locate the Tesseract executable from config, PATH, or common install paths."""
        if self.tesseract_cmd and Path(self.tesseract_cmd).is_file():
            return self.tesseract_cmd
        on_path = shutil.which("tesseract")
        if on_path:
            return on_path
        for candidate in COMMON_TESSERACT_PATHS:
            if candidate and Path(candidate).is_file():
                return candidate
        return None

    @property
    def llm_is_configured(self) -> bool:
        """Return True when an optional LLM provider has valid credentials."""
        if self.llm_provider == "none" or not self.llm_api_key.strip():
            return False
        if self.llm_provider == "azure_openai":
            return bool(
                self.azure_openai_endpoint.strip()
                and self.azure_openai_deployment.strip()
            )
        return bool(self.llm_base_url.strip() and self.llm_model.strip())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
