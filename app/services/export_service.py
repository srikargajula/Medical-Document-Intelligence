"""JSON and CSV export service producing real downloadable artifacts."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from app.core.config import Settings
from app.core.exceptions import ExportError
from app.utils.file_utils import ensure_within_directory


class ExportService:
    """Exports processed document records to structured JSON and CSV files."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def build_json_payload(self, document: dict[str, Any]) -> dict[str, Any]:
        """Construct the clean, structured JSON export payload for a document."""
        return {
            "document_id": document["document_id"],
            "original_filename": document["original_filename"],
            "document_type": document["document_type"],
            "processing_status": document["processing_status"],
            "review_status": document["review_status"],
            "validation_status": document["validation_status"],
            "extraction_source": document.get("extraction_source"),
            "page_count": document.get("page_count"),
            "extracted_data": document.get("extracted_data", {}),
            "original_extracted_data": document.get("original_extracted_data", {}),
            "missing_fields": document.get("missing_fields", []),
            "missing_optional_fields": document.get("missing_optional_fields", []),
            "validation_errors": document.get("validation_errors", []),
            "field_confidence": document.get("field_confidence", {}),
            "confidence_levels": document.get("confidence_levels", {}),
            "field_evidence": document.get("field_evidence", {}),
            "review_required": bool(document.get("review_required", False)),
            "reviewed_by": document.get("reviewed_by"),
            "reviewer_notes": document.get("reviewer_notes"),
            "processed_at": document.get("processed_at"),
            "reviewed_at": document.get("reviewed_at"),
        }

    def export_json(self, document: dict[str, Any]) -> Path:
        """Write structured JSON output to disk and return the file path."""
        try:
            payload = self.build_json_payload(document)
            filename = f"{document['document_id']}.json"
            output_path = ensure_within_directory(
                self.settings.export_path,
                self.settings.export_path / filename,
            )
            output_path.write_text(
                json.dumps(payload, indent=2, default=str, ensure_ascii=False),
                encoding="utf-8",
            )
            return output_path
        except Exception as exc:
            raise ExportError(f"Failed to export JSON for '{document.get('document_id')}': {exc}") from exc

    def export_csv(self, document: dict[str, Any]) -> Path:
        """Write extracted fields, evidence, and confidence scores to CSV via Pandas."""
        try:
            extracted_data = document.get("extracted_data", {}) or {}
            confidence = document.get("field_confidence", {}) or {}
            levels = document.get("confidence_levels", {}) or {}
            evidence = document.get("field_evidence", {}) or {}
            missing_req = set(document.get("missing_fields", []) or [])
            missing_opt = set(document.get("missing_optional_fields", []) or [])

            error_lookup: dict[str, list[str]] = {}
            for err in document.get("validation_errors", []) or []:
                field_name = err.get("field", "document")
                error_lookup.setdefault(field_name, []).append(err.get("message", ""))

            all_fields = list(
                dict.fromkeys(
                    list(extracted_data.keys())
                    + list(missing_req)
                    + list(missing_opt)
                )
            )

            rows: list[dict[str, Any]] = []
            for field_name in all_fields:
                ev = evidence.get(field_name) or {}
                if field_name in missing_req:
                    field_status = "MISSING_REQUIRED"
                elif field_name in missing_opt:
                    field_status = "MISSING_OPTIONAL"
                elif field_name in error_lookup:
                    field_status = "INVALID"
                else:
                    field_status = "VALID"

                rows.append(
                    {
                        "document_id": document["document_id"],
                        "document_type": document["document_type"],
                        "processing_status": document["processing_status"],
                        "review_status": document["review_status"],
                        "field_name": field_name,
                        "extracted_value": extracted_data.get(field_name),
                        "field_status": field_status,
                        "confidence_score": confidence.get(field_name),
                        "confidence_level": levels.get(field_name),
                        "page_number": ev.get("page_number"),
                        "extraction_method": ev.get("extraction_method"),
                        "source_text": ev.get("source_text"),
                        "validation_error": "; ".join(error_lookup.get(field_name, [])),
                    }
                )

            if not rows:
                rows.append(
                    {
                        "document_id": document["document_id"],
                        "document_type": document["document_type"],
                        "processing_status": document["processing_status"],
                        "review_status": document["review_status"],
                        "field_name": None,
                        "extracted_value": None,
                        "field_status": "NO_FIELDS_EXTRACTED",
                        "confidence_score": None,
                        "confidence_level": None,
                        "page_number": None,
                        "extraction_method": None,
                        "source_text": None,
                        "validation_error": "; ".join(error_lookup.get("document_type", [])),
                    }
                )

            df = pd.DataFrame(rows)
            filename = f"{document['document_id']}.csv"
            output_path = ensure_within_directory(
                self.settings.export_path,
                self.settings.export_path / filename,
            )
            df.to_csv(output_path, index=False, encoding="utf-8")
            return output_path
        except Exception as exc:
            raise ExportError(f"Failed to export CSV for '{document.get('document_id')}': {exc}") from exc
