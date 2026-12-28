"""Tests for human review corrections and immutable audit history."""

from __future__ import annotations

from pathlib import Path

from app.core.config import Settings
from app.database.repository import DocumentRepository
from app.services.pipeline_service import PipelineService
from tests.conftest import make_pdf_bytes


def test_human_review_preserves_original_and_logs_audit(
    tmp_path: Path,
    test_settings: Settings,
    repository: DocumentRepository,
) -> None:
    pdf_path = tmp_path / "missing_dob.pdf"
    pdf_path.write_bytes(
        make_pdf_bytes(
            "PATIENT INFORMATION SHEET",
            [
                "Patient Name: Marcus Holloway",
                "Patient ID: PAT-3092",
                "Gender: Male",
            ],
        )
    )

    repository.create_document(
        document_id="MED-0001",
        original_filename="missing_dob.pdf",
        stored_filename="MED-0001.pdf",
        file_path=str(pdf_path),
        mime_type="application/pdf",
        file_size_bytes=pdf_path.stat().st_size,
        file_extension=".pdf",
    )

    pipeline = PipelineService(test_settings, repository)
    processed = pipeline.process_document("MED-0001")
    assert processed["processing_status"] == "NEEDS_REVIEW"
    assert "date_of_birth" in processed["missing_fields"]
    assert processed["original_extracted_data"]["date_of_birth"] is None

    updated = pipeline.apply_human_review(
        document_id="MED-0001",
        corrections={"date_of_birth": "1985-04-12"},
        reviewer="dr_tester",
        notes="Verified against intake paper copy.",
        mark_reviewed=True,
    )

    assert updated["extracted_data"]["date_of_birth"] == "1985-04-12"
    # Original machine-extracted record MUST remain intact
    assert updated["original_extracted_data"]["date_of_birth"] is None
    assert updated["processing_status"] == "COMPLETED"
    assert updated["review_status"] == "REVIEWED"
    assert updated["missing_fields"] == []

    audit = repository.get_audit_log("MED-0001")
    actions = [entry["action"] for entry in audit]
    assert "FIELD_CORRECTION" in actions
    assert "MARK_REVIEWED" in actions
