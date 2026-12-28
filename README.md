# Medical Document Intelligence

**AI-Powered Medical Record Extraction and Validation System**

A production-style, locally runnable Python portfolio project that ingests synthetic medical and insurance documents (PDF, PNG, JPG), extracts text using **PyMuPDF** and **Tesseract OCR**, classifies document categories, converts unstructured text into validated structured JSON using **Pydantic**, detects missing or invalid fields, computes transparent **heuristic confidence scores**, supports **human-in-the-loop review with immutable audit trails**, and exports real **JSON** and **CSV** artifacts.

> **Disclaimer:** This project uses **100% synthetic, fictional data** exclusively. It is built as a software engineering and AI portfolio demonstration and is **not** a certified medical device and **not** intended for clinical decision-making or real patient data.

---

## 1. Project Overview

Healthcare administrative teams routinely process heterogeneous forms—patient intake sheets, encounter summaries, laboratory reports, and insurance claims—arriving as both digitally generated PDFs and scanned images. **Medical Document Intelligence** automates that end-to-end pipeline locally without requiring GPUs, Docker, or paid cloud APIs.

---

## 2. Problem Statement

Manual data entry from medical and insurance documents is slow, error-prone, and difficult to audit. Purely black-box LLM extraction introduces hallucination risks when fields are absent or formatted inconsistently. This system addresses both problems with:

- **Hybrid PDF + OCR ingestion** that handles digital PDFs fast and routes low-text/scanned pages to preprocessed Tesseract OCR.
- **Zero-hallucination structured extraction** where absent fields explicitly remain `null` and optional LLM outputs are grounded against source text before acceptance.
- **Strict Pydantic validation** with field-level error reporting and explicit `missing_fields` arrays.
- **Transparent confidence-based routing** so uncertain or incomplete documents are flagged `NEEDS_REVIEW` rather than silently approved.
- **Immutable auditability** preserving original machine-extracted values alongside human corrections.

---

## 3. Key Features

- **Multi-format Upload & Security Guards:** PDF, PNG, JPG validation (extension, MIME type, leading magic bytes, size limit, filename sanitization, path traversal protection).
- **Digital PDF & Scanned OCR Pipeline:** PyMuPDF page-level extraction with automatic scanned-page fallback to Pillow-preprocessed Tesseract OCR.
- **Document Classification:** Weighted rule-based classification (`patient_information`, `medical_encounter`, `laboratory_report`, `insurance_document`, `unknown`) with optional LLM fallback.
- **Modular Structured Extraction:** Predictable rule-based extraction with page number & source line evidence, date/numeric normalization, combined lab value+unit splitting, and optional provider-independent LLM extraction (OpenAI-compatible or Azure OpenAI).
- **Pydantic Schema Validation:** Separate models for all four document types with date, numeric, ID format, and enum/category checks.
- **Missing-Field Detection:** Separates missing **required** fields (`missing_fields`) from missing **optional** fields (`missing_optional_fields`).
- **Heuristic Confidence Scoring:** Transparent weighted scoring (`0.85+` HIGH, `0.60–0.84` MEDIUM, `<0.60` LOW) — explicitly documented as rule-based heuristics, **not** calibrated probabilities.
- **Human Review & Audit Trail:** Correct extracted values, add reviewer notes, sign off, and inspect full edit history while original extracted values stay untouched in SQLite.
- **Real Exports:** Download structured `.json` and Pandas-generated `.csv` files directly from the API or dashboard.
- **Streamlit Dashboard:** Clean healthcare SaaS-inspired interface for KPI monitoring, uploads, extraction inspection, human review, and downloads.

---

## 4. Technology Stack

| Layer | Technology |
| --- | --- |
| Language | Python 3.11+ (verified on Python 3.13) |
| Backend API | FastAPI + Uvicorn |
| Validation & Settings | Pydantic v2 + pydantic-settings |
| Digital PDF Extraction | PyMuPDF (`pymupdf`) |
| OCR & Preprocessing | Tesseract OCR (`pytesseract`) + Pillow |
| Optional LLM | Provider-independent HTTP client (`httpx`) for OpenAI-compatible & Azure OpenAI APIs |
| Persistence | SQLite (documents, review audit log, pipeline events) |
| CSV Export | Pandas |
| Dashboard | Streamlit |
| Sample Generation | ReportLab + Pillow |
| Testing | Pytest + FastAPI `TestClient` |

---

## 5. Architecture Diagram

```mermaid
flowchart TD
    User["User / Streamlit Dashboard"] -->|Upload PDF/PNG/JPG| API["FastAPI REST API"]
    API --> Loader["Document Loader\n(MIME, Magic Bytes, Size, Safe Naming)"]
    Loader --> Storage[("Local Storage")]
    Loader --> DB[("SQLite Database\n+ Audit Log")]

    API -->|POST /process| Pipeline["Pipeline Service"]
    Pipeline --> PDF["PyMuPDF Extractor"]
    PDF -->|Sufficient text| Classify["Document Classifier\n(Rule-Based + Optional LLM)"]
    PDF -->|Low text / Image| OCR["OCR Service\n(Pillow Preprocess + Tesseract)"]
    OCR --> Classify

    Classify --> Extract["Extraction Service\n(Rule-Based + Grounded Optional LLM)"]
    Extract --> Validate["Validation Service\n(Pydantic Models + Missing Fields)"]
    Validate --> Score["Confidence Service\n(Heuristic Scoring & Thresholds)"]
    Score --> DB

    DB --> Review["Human Review Workflow\n(Preserves Original Values)"]
    Review --> DB
    DB --> Export["Export Service\n(JSON & Pandas CSV)"]
    Export --> User
```

---

## 6. Document Processing Workflow

1. **Upload:** Validate extension, MIME type, file signature (magic bytes), and size limit; assign sequential ID (`MED-0001`).
2. **Text Extraction:** Extract embedded text per page with PyMuPDF. Pages below `OCR_MIN_PDF_TEXT_CHARS` (or PNG/JPG uploads) are preprocessed (grayscale, upscale, auto-contrast, sharpen, denoise, adaptive threshold) and passed to Tesseract OCR.
3. **Classification:** Score extracted text against weighted keyword sets per category; optionally fall back to an LLM when ambiguous and configured.
4. **Structured Extraction:** Extract category-specific fields while recording page numbers and source lines. Normalize dates to `YYYY-MM-DD` and currency/numeric strings to floats. Keep absent values `null`.
5. **Validation:** Run Pydantic model validation to flag missing required fields, missing optional fields, invalid dates, non-numeric values, and format mismatches.
6. **Confidence Scoring:** Compute per-field heuristic scores using extraction method (25%), match quality (25%), validation result (25%), OCR/text quality (15%), and evidence presence (10%). Documents with missing critical fields, validation errors, or low/medium confidence are marked `NEEDS_REVIEW`.
7. **Human Review:** Reviewers edit fields, save notes, and mark documents `REVIEWED`. Original values remain immutable in SQLite and every change is logged in `review_audit_log`.
8. **Export:** Generate downloadable JSON and CSV files reflecting the validated current state plus provenance metadata.

---

## 7. Project Directory Structure

```text
medical-document-intelligence/
├── app/
│   ├── main.py                      # FastAPI application entrypoint
│   ├── api/
│   │   ├── dependencies.py          # Injectable settings, DB, and service providers
│   │   └── routes/
│   │       ├── health.py            # GET /health
│   │       └── documents.py         # All /documents endpoints
│   ├── core/
│   │   ├── config.py                # Pydantic Settings & Tesseract auto-detection
│   │   ├── exceptions.py            # Domain exceptions with HTTP status codes
│   │   └── logging.py               # Structured logging without document leakage
│   ├── models/
│   │   ├── common.py                # Enums, evidence, validation error models
│   │   ├── patient.py               # PatientInformationSheet model
│   │   ├── encounter.py             # MedicalEncounterReport model
│   │   ├── laboratory.py            # LaboratoryReport model
│   │   └── insurance.py             # InsuranceDocument model
│   ├── schemas/
│   │   └── document.py              # FastAPI request/response schemas
│   ├── services/
│   │   ├── document_loader.py       # Safe upload validation & local storage
│   │   ├── pdf_extractor.py         # PyMuPDF extraction + OCR fallback
│   │   ├── ocr_service.py           # Pillow preprocessing + pytesseract wrapper
│   │   ├── llm_service.py           # Optional OpenAI / Azure OpenAI client
│   │   ├── document_classifier.py   # Rule-based + optional LLM classification
│   │   ├── extraction_service.py    # Modular field extraction & normalization
│   │   ├── validation_service.py    # Pydantic validation & missing-field detection
│   │   ├── confidence_service.py    # Transparent heuristic confidence scoring
│   │   ├── pipeline_service.py      # End-to-end orchestrator & human review
│   │   └── export_service.py        # JSON & Pandas CSV exports
│   ├── database/
│   │   ├── db.py                    # SQLite schema & connection manager
│   │   └── repository.py            # CRUD & immutable audit trail repository
│   └── utils/
│       ├── file_utils.py            # Filename sanitization, magic bytes, path safety
│       └── text_utils.py            # Date/numeric/phone normalization helpers
├── frontend/
│   └── dashboard.py                 # Streamlit dashboard
├── sample_documents/                # 14 generated synthetic PDFs & scanned images
│   ├── patient_information/
│   ├── encounter_reports/
│   ├── laboratory_reports/
│   └── insurance_documents/
├── scripts/
│   └── generate_samples.py          # Script to regenerate all synthetic samples
├── tests/                           # Pytest suite (unit + TestClient integration)
├── storage/                         # Local uploads & SQLite database (gitignored)
├── exports/                         # Generated JSON/CSV files (gitignored)
├── .env.example
├── .gitignore
├── pytest.ini
├── requirements.txt
├── LICENSE
└── README.md
```

---

## 8. Installation Instructions

### 1. Clone and create a virtual environment

```bash
git clone https://github.com/srikargajula/Medical-Document-Intelligence.git
cd Medical-Document-Intelligence

python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux / macOS:
source .venv/bin/activate
```

### 2. Install Python dependencies

```bash
pip install -r requirements.txt
```

> **Windows Note:** `requirements.txt` includes `msvc-runtime` on Windows so PyMuPDF has the required `MSVCP140.dll` runtime even if the Microsoft Visual C++ Redistributable is not installed system-wide.

### 3. Install Tesseract OCR (Required only for scanned PDFs and PNG/JPG images)

- **Windows:**
  Download the installer from UB Mannheim:
  https://github.com/UB-Mannheim/tesseract/wiki
  (or run `winget install UB-Mannheim.TesseractOCR`).
  The app auto-detects `C:\Program Files\Tesseract-OCR\tesseract.exe`, or you can set `TESSERACT_CMD` in `.env`.
- **Ubuntu / Debian:**
  ```bash
  sudo apt-get update && sudo apt-get install -y tesseract-ocr
  ```
- **macOS (Homebrew):**
  ```bash
  brew install tesseract
  ```

> **Note:** Digitally generated PDFs work completely without Tesseract installed.

### 4. Generate synthetic sample documents

```bash
python scripts/generate_samples.py
```

This creates 14 synthetic documents across all four categories, including digital PDFs, scanned-style images, scanned image-only PDFs, missing required fields, invalid dates, non-numeric results, and inconsistent formatting.

### 5. Start the FastAPI backend

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Interactive Swagger docs: `http://127.0.0.1:8000/docs`

### 6. Start the Streamlit dashboard (in a second terminal)

```bash
streamlit run frontend/dashboard.py
```

Dashboard URL: `http://localhost:8501`

---

## 9. Environment Configuration

Copy `.env.example` to `.env` to customize behavior:

```bash
cp .env.example .env
```

Key options:
- `MAX_UPLOAD_SIZE_MB=15` — Maximum accepted upload file size.
- `TESSERACT_CMD=` — Optional explicit path to the Tesseract binary.
- `OCR_DPI=250` — DPI when rendering scanned PDF pages for OCR.
- `OCR_MIN_PDF_TEXT_CHARS=80` — Threshold below which a PDF page triggers OCR fallback.
- `CONFIDENCE_HIGH_THRESHOLD=0.85` / `CONFIDENCE_MEDIUM_THRESHOLD=0.60` — Review routing thresholds.
- `LLM_PROVIDER=none` — Set to `openai` or `azure_openai` with `LLM_API_KEY` and `LLM_ENABLE_EXTRACTION=true` / `LLM_ENABLE_CLASSIFICATION=true` to enable optional LLM assistance. Never commit `.env` or API keys.

---

## 10. API Endpoint Documentation

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/health` | Application health, DB, Tesseract OCR, and LLM status |
| `POST` | `/documents/upload` | Upload PDF, PNG, or JPG (`?auto_process=true` optional) |
| `POST` | `/documents/{document_id}/process` | Run extraction, classification, validation, and scoring |
| `GET` | `/documents` | List documents (filter by `status`, `document_type`, `review_required`) |
| `GET` | `/documents/stats/summary` | Aggregate KPI counts for the dashboard |
| `GET` | `/documents/{document_id}` | Full structured extraction, evidence, confidence, and review details |
| `GET` | `/documents/{document_id}/status` | Lightweight processing and review status |
| `GET` | `/documents/{document_id}/validation` | Validation status, missing fields, errors, and scores |
| `PATCH` | `/documents/{document_id}/review` | Submit field corrections and optionally mark reviewed |
| `POST` | `/documents/{document_id}/review/complete` | Mark a document as reviewed |
| `GET` | `/documents/{document_id}/audit` | Retrieve immutable human review audit trail |
| `GET` | `/documents/{document_id}/export/json` | Download structured JSON file |
| `GET` | `/documents/{document_id}/export/csv` | Download structured CSV file |
| `GET` | `/docs` | FastAPI Swagger UI |

---

## 11. Sample JSON Extraction Output

```json
{
  "document_id": "MED-0001",
  "original_filename": "lab_hemoglobin_complete.pdf",
  "document_type": "laboratory_report",
  "processing_status": "COMPLETED",
  "review_status": "NOT_REQUIRED",
  "validation_status": "VALID",
  "extraction_source": "pdf_text",
  "page_count": 1,
  "extracted_data": {
    "patient_name": "John Smith",
    "lab_id": "LAB-5501",
    "test_name": "Hemoglobin",
    "test_result": 13.5,
    "reference_range": "12.0-16.0",
    "unit": "g/dL",
    "test_date": "2026-10-15"
  },
  "missing_fields": [],
  "missing_optional_fields": [],
  "validation_errors": [],
  "field_confidence": {
    "patient_name": 0.96,
    "lab_id": 0.96,
    "test_name": 0.96,
    "test_result": 0.96,
    "reference_range": 0.96,
    "unit": 0.96,
    "test_date": 0.96
  },
  "review_required": false
}
```

---

## 12. Dashboard Screenshots Instructions

To capture screenshots for your GitHub repository:

1. Start both the FastAPI backend (`uvicorn app.main:app --reload`) and Streamlit frontend (`streamlit run frontend/dashboard.py`).
2. Upload 4–6 files from `sample_documents/` (including a complete lab report, a document with a missing field, and a document with an invalid date).
3. Capture screenshots of:
   - **Dashboard** (KPI cards + category distribution chart + history table).
   - **Extraction Results** (structured table with heuristic scores, source evidence, and export buttons).
   - **Human Review** (side-by-side original vs. edited fields + audit trail).
4. Save images under `docs/screenshots/` and embed them in this section using Markdown image syntax.

---

## 13. Test Execution Instructions

Run the complete automated test suite:

```bash
pytest
```

The test suite covers PDF extraction, OCR preprocessing and fallback behavior, document classification, structured extraction and normalization, LLM hallucination grounding guards, Pydantic validation, missing-field detection, heuristic confidence scoring, JSON/CSV exports, human review audit persistence, and FastAPI `TestClient` integration tests including security checks.

---

## 14. Known Limitations

- **Single-test lab schema:** The laboratory report model currently represents one primary test result per document rather than multi-row chemistry panels.
- **Label-based rule engine:** Heavily unstructured free-text clinical notes or non-standard tabular layouts perform best with the optional LLM extractor enabled.
- **Heuristic confidence scores:** Confidence numbers are explainable rule-based indicators, **not** calibrated probabilities trained on labeled clinical corpora.
- **External Tesseract binary:** OCR on scanned PDFs and images requires Tesseract to be installed on the host OS.
- **No authentication/RBAC:** Designed for local single-user portfolio demonstration, not multi-tenant production deployment.

---

## 15. Future Improvements

- Multi-analyte table extraction for full CBC/CMP laboratory panels.
- Authentication, role-based access control, and encrypted document storage.
- Batch folder upload and asynchronous background processing queue.
- Calibrated ML-based confidence scoring evaluated on benchmark synthetic datasets.
- Optional containerization (`Dockerfile` / `docker-compose.yml`) for one-command deployment.
