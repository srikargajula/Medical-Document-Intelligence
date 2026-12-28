"""End-to-end FastAPI TestClient integration tests."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from tests.conftest import make_pdf_bytes


def test_health_endpoint(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database_ready"] is True


def test_full_upload_process_review_and_export_flow(client: TestClient) -> None:
    pdf_bytes = make_pdf_bytes(
        "LABORATORY REPORT",
        [
            "Patient Name: John Smith",
            "Lab ID: LAB-5501",
            "Test Name: Hemoglobin",
            "Test Result: 13.5",
            "Unit: g/dL",
            "Reference Range: 12.0-16.0",
            "Test Date: 2026-10-15",
        ],
    )

    # 1. Upload
    upload = client.post(
        "/documents/upload",
        files={"file": ("lab_report.pdf", pdf_bytes, "application/pdf")},
    )
    assert upload.status_code == 201
    doc_id = upload.json()["document_id"]
    assert upload.json()["processing_status"] == "UPLOADED"

    # 2. Process
    proc = client.post(f"/documents/{doc_id}/process")
    assert proc.status_code == 200
    detail = proc.json()
    assert detail["document_type"] == "laboratory_report"
    assert detail["processing_status"] == "COMPLETED"
    assert detail["extracted_data"]["test_result"] == 13.5
    assert detail["missing_fields"] == []

    # 3. List & stats
    listing = client.get("/documents")
    assert listing.status_code == 200
    assert listing.json()["total"] == 1

    stats = client.get("/documents/stats/summary")
    assert stats.status_code == 200
    assert stats.json()["completed_documents"] == 1

    # 4. Status & validation
    status_resp = client.get(f"/documents/{doc_id}/status")
    assert status_resp.status_code == 200
    assert status_resp.json()["processing_status"] == "COMPLETED"

    val_resp = client.get(f"/documents/{doc_id}/validation")
    assert val_resp.status_code == 200
    assert val_resp.json()["validation_status"] == "VALID"

    # 5. Human review correction
    rev = client.patch(
        f"/documents/{doc_id}/review",
        json={
            "corrections": {"unit": "g/dL"},
            "reviewer": "qa_reviewer",
            "notes": "Confirmed unit formatting.",
            "mark_reviewed": True,
        },
    )
    assert rev.status_code == 200
    assert rev.json()["review_status"] == "REVIEWED"

    audit = client.get(f"/documents/{doc_id}/audit")
    assert audit.status_code == 200
    assert any(a["action"] == "MARK_REVIEWED" for a in audit.json())

    # 6. Export JSON
    json_exp = client.get(f"/documents/{doc_id}/export/json")
    assert json_exp.status_code == 200
    assert json_exp.headers["content-type"].startswith("application/json")
    exported = json.loads(json_exp.text)
    assert exported["document_id"] == doc_id
    assert exported["extracted_data"]["patient_name"] == "John Smith"

    # 7. Export CSV
    csv_exp = client.get(f"/documents/{doc_id}/export/csv")
    assert csv_exp.status_code == 200
    assert "text/csv" in csv_exp.headers["content-type"]
    assert "field_name" in csv_exp.text
    assert "Hemoglobin" in csv_exp.text


def test_upload_rejects_unsupported_extension(client: TestClient) -> None:
    resp = client.post(
        "/documents/upload",
        files={"file": ("notes.txt", b"hello world", "text/plain")},
    )
    assert resp.status_code == 415


def test_upload_rejects_spoofed_pdf_magic_bytes(client: TestClient) -> None:
    resp = client.post(
        "/documents/upload",
        files={"file": ("fake.pdf", b"not really a pdf", "application/pdf")},
    )
    assert resp.status_code == 400


def test_upload_rejects_empty_file(client: TestClient) -> None:
    resp = client.post(
        "/documents/upload",
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert resp.status_code == 400


def test_missing_document_returns_404(client: TestClient) -> None:
    assert client.get("/documents/MED-9999").status_code == 404
    assert client.get("/documents/MED-9999/status").status_code == 404
    assert client.get("/documents/MED-9999/validation").status_code == 404
    assert client.post("/documents/MED-9999/process").status_code == 404


def test_upload_sanitizes_path_traversal_filename(client: TestClient) -> None:
    pdf_bytes = make_pdf_bytes("PATIENT INFORMATION SHEET", ["Patient Name: Safe Test"])
    resp = client.post(
        "/documents/upload",
        files={"file": ("../../etc/passwd.pdf", pdf_bytes, "application/pdf")},
    )
    assert resp.status_code == 201
    assert ".." not in resp.json()["filename"]
    assert "/" not in resp.json()["filename"]
