"""Repository layer encapsulating all SQLite reads, writes, and audit trails."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.exceptions import DocumentNotFoundError
from app.database.db import get_connection, init_database


def _utc_now() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def _dumps(value: Any) -> str:
    """Serialize Python objects safely to JSON strings."""
    return json.dumps(value, default=str, ensure_ascii=False)


def _loads(value: str | None, default: Any) -> Any:
    """Deserialize JSON text from SQLite, falling back to ``default``."""
    if not value:
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return default


class DocumentRepository:
    """Data access layer for documents, corrections audit trail, and pipeline events."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        init_database(db_path)

    def generate_next_document_id(self) -> str:
        """Generate the next sequential document ID (e.g., ``MED-0001``)."""
        with get_connection(self.db_path) as conn:
            rows = conn.execute("SELECT document_id FROM documents").fetchall()
        max_num = 0
        for row in rows:
            doc_id = str(row["document_id"])
            if doc_id.startswith("MED-"):
                suffix = doc_id[4:]
                if suffix.isdigit():
                    max_num = max(max_num, int(suffix))
        return f"MED-{max_num + 1:04d}"

    def create_document(
        self,
        *,
        document_id: str,
        original_filename: str,
        stored_filename: str,
        file_path: str,
        mime_type: str,
        file_size_bytes: int,
        file_extension: str,
    ) -> dict[str, Any]:
        """Insert a newly uploaded document record."""
        now = _utc_now()
        with get_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO documents (
                    document_id, original_filename, stored_filename, file_path,
                    mime_type, file_size_bytes, file_extension,
                    processing_status, review_status, review_required, validation_status,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'UPLOADED', 'NOT_REQUIRED', 0, 'UNKNOWN', ?, ?)
                """,
                (
                    document_id,
                    original_filename,
                    stored_filename,
                    file_path,
                    mime_type,
                    file_size_bytes,
                    file_extension,
                    now,
                    now,
                ),
            )
            self._log_event_conn(conn, document_id, "upload", "SUCCESS", f"Uploaded {file_size_bytes} bytes")
        return self.get_document(document_id)

    def get_document(self, document_id: str) -> dict[str, Any]:
        """Fetch a single document record with JSON columns decoded."""
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM documents WHERE document_id = ?",
                (document_id,),
            ).fetchone()
        if row is None:
            raise DocumentNotFoundError(document_id)
        return self._row_to_dict(row)

    def list_documents(
        self,
        *,
        processing_status: str | None = None,
        document_type: str | None = None,
        review_required: bool | None = None,
    ) -> list[dict[str, Any]]:
        """List documents with optional status, type, and review filters."""
        clauses: list[str] = []
        params: list[Any] = []
        if processing_status:
            clauses.append("processing_status = ?")
            params.append(processing_status)
        if document_type:
            clauses.append("document_type = ?")
            params.append(document_type)
        if review_required is not None:
            clauses.append("review_required = ?")
            params.append(1 if review_required else 0)

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM documents {where} ORDER BY created_at DESC, document_id DESC"
        with get_connection(self.db_path) as conn:
            rows = conn.execute(sql, params).fetchall()
        return [self._row_to_dict(row) for row in rows]

    def update_processing_result(
        self,
        *,
        document_id: str,
        page_count: int | None,
        extraction_source: str | None,
        document_type: str,
        classification_confidence: float | None,
        classification_method: str | None,
        processing_status: str,
        review_status: str,
        review_required: bool,
        validation_status: str,
        raw_text: str | None,
        page_extractions: list[dict[str, Any]],
        extracted_data: dict[str, Any],
        field_evidence: dict[str, Any],
        field_confidence: dict[str, float],
        confidence_levels: dict[str, str],
        missing_fields: list[str],
        missing_optional_fields: list[str],
        validation_errors: list[dict[str, Any]],
        error_message: str | None = None,
    ) -> dict[str, Any]:
        """Persist complete pipeline output for a document."""
        now = _utc_now()
        with get_connection(self.db_path) as conn:
            existing = conn.execute(
                "SELECT document_id FROM documents WHERE document_id = ?",
                (document_id,),
            ).fetchone()
            if existing is None:
                raise DocumentNotFoundError(document_id)

            conn.execute(
                """
                UPDATE documents SET
                    page_count = ?,
                    extraction_source = ?,
                    document_type = ?,
                    classification_confidence = ?,
                    classification_method = ?,
                    processing_status = ?,
                    review_status = ?,
                    review_required = ?,
                    validation_status = ?,
                    raw_text = ?,
                    page_texts_json = ?,
                    original_extracted_data_json = ?,
                    current_extracted_data_json = ?,
                    field_evidence_json = ?,
                    field_confidence_json = ?,
                    confidence_levels_json = ?,
                    missing_fields_json = ?,
                    missing_optional_fields_json = ?,
                    validation_errors_json = ?,
                    error_message = ?,
                    processed_at = ?,
                    updated_at = ?
                WHERE document_id = ?
                """,
                (
                    page_count,
                    extraction_source,
                    document_type,
                    classification_confidence,
                    classification_method,
                    processing_status,
                    review_status,
                    1 if review_required else 0,
                    validation_status,
                    raw_text,
                    _dumps(page_extractions),
                    _dumps(extracted_data),
                    _dumps(extracted_data),
                    _dumps(field_evidence),
                    _dumps(field_confidence),
                    _dumps(confidence_levels),
                    _dumps(missing_fields),
                    _dumps(missing_optional_fields),
                    _dumps(validation_errors),
                    error_message,
                    now,
                    now,
                    document_id,
                ),
            )
            self._log_event_conn(
                conn,
                document_id,
                "pipeline_complete",
                processing_status,
                f"type={document_type}, validation={validation_status}, missing={len(missing_fields)}",
            )
        return self.get_document(document_id)

    def mark_processing_failed(self, document_id: str, error_message: str) -> dict[str, Any]:
        """Mark a document as FAILED while preserving its upload metadata."""
        now = _utc_now()
        with get_connection(self.db_path) as conn:
            conn.execute(
                """
                UPDATE documents SET
                    processing_status = 'FAILED',
                    review_status = 'PENDING_REVIEW',
                    review_required = 1,
                    validation_status = 'INVALID',
                    error_message = ?,
                    processed_at = ?,
                    updated_at = ?
                WHERE document_id = ?
                """,
                (error_message, now, now, document_id),
            )
            self._log_event_conn(conn, document_id, "pipeline_failed", "FAILED", error_message)
        return self.get_document(document_id)

    def apply_review_corrections(
        self,
        *,
        document_id: str,
        updated_extracted_data: dict[str, Any],
        field_changes: list[tuple[str, Any, Any]],
        field_evidence: dict[str, Any],
        field_confidence: dict[str, float],
        confidence_levels: dict[str, str],
        missing_fields: list[str],
        missing_optional_fields: list[str],
        validation_errors: list[dict[str, Any]],
        validation_status: str,
        processing_status: str,
        review_status: str,
        review_required: bool,
        reviewer: str,
        notes: str | None,
        mark_reviewed: bool,
    ) -> dict[str, Any]:
        """Persist human field edits without overwriting original extracted data."""
        now = _utc_now()
        reviewed_at = now if mark_reviewed else None
        with get_connection(self.db_path) as conn:
            existing = conn.execute(
                "SELECT reviewed_at FROM documents WHERE document_id = ?",
                (document_id,),
            ).fetchone()
            if existing is None:
                raise DocumentNotFoundError(document_id)

            final_reviewed_at = reviewed_at or existing["reviewed_at"]
            conn.execute(
                """
                UPDATE documents SET
                    current_extracted_data_json = ?,
                    field_evidence_json = ?,
                    field_confidence_json = ?,
                    confidence_levels_json = ?,
                    missing_fields_json = ?,
                    missing_optional_fields_json = ?,
                    validation_errors_json = ?,
                    validation_status = ?,
                    processing_status = ?,
                    review_status = ?,
                    review_required = ?,
                    reviewer_notes = COALESCE(?, reviewer_notes),
                    reviewed_by = ?,
                    reviewed_at = ?,
                    updated_at = ?
                WHERE document_id = ?
                """,
                (
                    _dumps(updated_extracted_data),
                    _dumps(field_evidence),
                    _dumps(field_confidence),
                    _dumps(confidence_levels),
                    _dumps(missing_fields),
                    _dumps(missing_optional_fields),
                    _dumps(validation_errors),
                    validation_status,
                    processing_status,
                    review_status,
                    1 if review_required else 0,
                    notes,
                    reviewer,
                    final_reviewed_at,
                    now,
                    document_id,
                ),
            )

            for field_name, old_val, new_val in field_changes:
                conn.execute(
                    """
                    INSERT INTO review_audit_log (
                        document_id, action, field_name, old_value, new_value,
                        reviewer, notes, created_at
                    ) VALUES (?, 'FIELD_CORRECTION', ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        document_id,
                        field_name,
                        None if old_val is None else str(old_val),
                        None if new_val is None else str(new_val),
                        reviewer,
                        notes,
                        now,
                    ),
                )

            if mark_reviewed:
                conn.execute(
                    """
                    INSERT INTO review_audit_log (
                        document_id, action, field_name, old_value, new_value,
                        reviewer, notes, created_at
                    ) VALUES (?, 'MARK_REVIEWED', NULL, NULL, ?, ?, ?, ?)
                    """,
                    (document_id, review_status, reviewer, notes, now),
                )

        return self.get_document(document_id)

    def get_audit_log(self, document_id: str) -> list[dict[str, Any]]:
        """Return chronological review and correction audit entries for a document."""
        # Confirm document exists
        self.get_document(document_id)
        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT id, document_id, action, field_name, old_value, new_value,
                       reviewer, notes, created_at
                FROM review_audit_log
                WHERE document_id = ?
                ORDER BY id DESC
                """,
                (document_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def log_event(self, document_id: str, stage: str, status: str, details: str | None = None) -> None:
        """Record a pipeline lifecycle event."""
        with get_connection(self.db_path) as conn:
            self._log_event_conn(conn, document_id, stage, status, details)

    def get_dashboard_stats(self) -> dict[str, Any]:
        """Compute aggregate counts for the dashboard."""
        with get_connection(self.db_path) as conn:
            status_rows = conn.execute(
                "SELECT processing_status, COUNT(*) AS cnt FROM documents GROUP BY processing_status"
            ).fetchall()
            type_rows = conn.execute(
                "SELECT document_type, COUNT(*) AS cnt FROM documents GROUP BY document_type"
            ).fetchall()
            reviewed_row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM documents WHERE review_status = 'REVIEWED'"
            ).fetchone()
            total_row = conn.execute("SELECT COUNT(*) AS cnt FROM documents").fetchone()

        status_counts = {row["processing_status"]: int(row["cnt"]) for row in status_rows}
        type_counts = {row["document_type"]: int(row["cnt"]) for row in type_rows}
        return {
            "total_documents": int(total_row["cnt"]) if total_row else 0,
            "completed_documents": status_counts.get("COMPLETED", 0),
            "needs_review_documents": status_counts.get("NEEDS_REVIEW", 0),
            "failed_documents": status_counts.get("FAILED", 0),
            "uploaded_documents": status_counts.get("UPLOADED", 0),
            "reviewed_documents": int(reviewed_row["cnt"]) if reviewed_row else 0,
            "by_document_type": type_counts,
        }

    def ping(self) -> bool:
        """Verify SQLite connectivity."""
        try:
            with get_connection(self.db_path) as conn:
                conn.execute("SELECT 1")
            return True
        except sqlite3.Error:
            return False

    @staticmethod
    def _log_event_conn(
        conn: sqlite3.Connection,
        document_id: str,
        stage: str,
        status: str,
        details: str | None = None,
    ) -> None:
        conn.execute(
            """
            INSERT INTO processing_events (document_id, stage, status, details, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (document_id, stage, status, details, _utc_now()),
        )

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "document_id": row["document_id"],
            "original_filename": row["original_filename"],
            "stored_filename": row["stored_filename"],
            "file_path": row["file_path"],
            "mime_type": row["mime_type"],
            "file_size_bytes": int(row["file_size_bytes"]),
            "file_extension": row["file_extension"],
            "page_count": row["page_count"],
            "extraction_source": row["extraction_source"],
            "document_type": row["document_type"] or "unknown",
            "classification_confidence": row["classification_confidence"],
            "classification_method": row["classification_method"],
            "processing_status": row["processing_status"],
            "review_status": row["review_status"],
            "review_required": bool(row["review_required"]),
            "validation_status": row["validation_status"],
            "raw_text": row["raw_text"],
            "page_extractions": _loads(row["page_texts_json"], []),
            "original_extracted_data": _loads(row["original_extracted_data_json"], {}),
            "extracted_data": _loads(row["current_extracted_data_json"], {}),
            "field_evidence": _loads(row["field_evidence_json"], {}),
            "field_confidence": _loads(row["field_confidence_json"], {}),
            "confidence_levels": _loads(row["confidence_levels_json"], {}),
            "missing_fields": _loads(row["missing_fields_json"], []),
            "missing_optional_fields": _loads(row["missing_optional_fields_json"], []),
            "validation_errors": _loads(row["validation_errors_json"], []),
            "error_message": row["error_message"],
            "reviewer_notes": row["reviewer_notes"],
            "reviewed_by": row["reviewed_by"],
            "created_at": row["created_at"],
            "processed_at": row["processed_at"],
            "reviewed_at": row["reviewed_at"],
            "updated_at": row["updated_at"],
        }
