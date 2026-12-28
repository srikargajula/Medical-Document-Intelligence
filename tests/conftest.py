"""Shared pytest fixtures providing isolated temp storage, DB, and sample PDFs."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas

from app.core.config import Settings, get_settings
from app.database.repository import DocumentRepository
from app.main import create_app


def make_pdf_bytes(title: str, lines: list[str]) -> bytes:
    """Generate a minimal real digital PDF in memory using ReportLab."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=LETTER)
    _, height = LETTER
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, height - 60, title)
    c.setFont("Helvetica", 11)
    y = height - 100
    for line in lines:
        c.drawString(50, y, line)
        y -= 20
    c.save()
    return buf.getvalue()


def make_image_bytes(text: str = "LABORATORY REPORT\nPatient Name: Test User") -> bytes:
    """Generate a minimal real PNG image in memory using Pillow."""
    img = Image.new("RGB", (600, 220), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((20, 30), text, fill=(0, 0, 0))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture()
def test_settings(tmp_path: Path) -> Settings:
    """Return isolated Settings pointing to temporary directories and SQLite DB."""
    return Settings(
        storage_dir=str(tmp_path / "storage"),
        export_dir=str(tmp_path / "exports"),
        database_path=str(tmp_path / "storage" / "test.db"),
        llm_provider="none",
        llm_api_key="",
        tesseract_cmd="",
    )


@pytest.fixture()
def repository(test_settings: Settings) -> DocumentRepository:
    """Return a clean SQLite repository per test."""
    return DocumentRepository(test_settings.db_path)


@pytest.fixture()
def client(test_settings: Settings):
    """Return a FastAPI TestClient wired to isolated temp settings."""
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: test_settings
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
