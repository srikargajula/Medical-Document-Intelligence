"""SQLite connection management and schema initialization."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS documents (
    document_id TEXT PRIMARY KEY,
    original_filename TEXT NOT NULL,
    stored_filename TEXT NOT NULL,
    file_path TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    file_size_bytes INTEGER NOT NULL,
    file_extension TEXT NOT NULL,
    page_count INTEGER,
    extraction_source TEXT,
    document_type TEXT NOT NULL DEFAULT 'unknown',
    classification_confidence REAL,
    classification_method TEXT,
    processing_status TEXT NOT NULL,
    review_status TEXT NOT NULL DEFAULT 'NOT_REQUIRED',
    review_required INTEGER NOT NULL DEFAULT 0,
    validation_status TEXT NOT NULL DEFAULT 'UNKNOWN',
    raw_text TEXT,
    page_texts_json TEXT,
    original_extracted_data_json TEXT,
    current_extracted_data_json TEXT,
    field_evidence_json TEXT,
    field_confidence_json TEXT,
    confidence_levels_json TEXT,
    missing_fields_json TEXT,
    missing_optional_fields_json TEXT,
    validation_errors_json TEXT,
    error_message TEXT,
    reviewer_notes TEXT,
    reviewed_by TEXT,
    created_at TEXT NOT NULL,
    processed_at TEXT,
    reviewed_at TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS review_audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id TEXT NOT NULL,
    action TEXT NOT NULL,
    field_name TEXT,
    old_value TEXT,
    new_value TEXT,
    reviewer TEXT,
    notes TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (document_id) REFERENCES documents (document_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS processing_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id TEXT NOT NULL,
    stage TEXT NOT NULL,
    status TEXT NOT NULL,
    details TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (document_id) REFERENCES documents (document_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_documents_status ON documents (processing_status);
CREATE INDEX IF NOT EXISTS idx_documents_type ON documents (document_type);
CREATE INDEX IF NOT EXISTS idx_audit_document ON review_audit_log (document_id);
CREATE INDEX IF NOT EXISTS idx_events_document ON processing_events (document_id);
"""


def init_database(db_path: Path) -> None:
    """Create database parent directories and initialize all required tables."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(str(db_path)) as conn:
        conn.executescript(SCHEMA_SQL)
        conn.commit()


@contextmanager
def get_connection(db_path: Path) -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection configured with row dict access and foreign keys."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
