"""Minimal, stylish Streamlit dashboard for Medical Document Intelligence.

Run with:
    streamlit run frontend/dashboard.py
"""

from __future__ import annotations

import os
from typing import Any

import pandas as pd
import requests
import streamlit as st

API_BASE_URL = os.getenv("BACKEND_API_URL", "http://127.0.0.1:8000").rstrip("/")

st.set_page_config(
    page_title="MedDoc Intelligence",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Aesthetic, minimal, calm healthcare SaaS design system
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    }

    /* Soft off-white canvas */
    .stApp {
        background-color: #f8fafb;
        color: #111827;
    }

    /* Hide noisy default Streamlit chrome while keeping sidebar toggle */
    #MainMenu { visibility: hidden; }
    footer { visibility: hidden; }
    div[data-testid="stToolbar"] { visibility: hidden; }
    header[data-testid="stHeader"] {
        background: transparent;
        height: 2.5rem;
    }

    .block-container {
        padding-top: 3.6rem;
        padding-bottom: 3rem;
        max-width: 1240px;
    }

    /* Minimal crisp sidebar */
    section[data-testid="stSidebar"] {
        background-color: #ffffff;
        border-right: 1px solid #e9edf1;
    }
    section[data-testid="stSidebar"] .block-container {
        padding-top: 1.6rem;
    }

    .brand-lockup {
        display: flex;
        align-items: center;
        gap: 10px;
        margin-bottom: 4px;
    }
    .brand-dot {
        width: 30px;
        height: 30px;
        border-radius: 9px;
        background: linear-gradient(135deg, #0d6e6e 0%, #0f4c5c 100%);
        color: #ffffff;
        display: flex;
        align-items: center;
        justify-content: center;
        font-weight: 700;
        font-size: 0.95rem;
        box-shadow: 0 2px 8px rgba(13, 110, 110, 0.22);
    }
    .brand-title {
        font-size: 1.05rem;
        font-weight: 700;
        color: #0f172a;
        letter-spacing: -0.02em;
    }
    .brand-sub {
        font-size: 0.78rem;
        color: #64748b;
        margin-bottom: 18px;
        margin-left: 40px;
    }

    /* Radio nav styled like modern SaaS menu */
    section[data-testid="stSidebar"] div[role="radiogroup"] {
        width: 100%;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] > label {
        width: 100%;
        box-sizing: border-box;
        padding: 9px 14px;
        border-radius: 10px;
        margin-bottom: 4px;
        transition: all 0.15s ease;
        border: 1px solid transparent;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] > label:hover {
        background-color: #f1f6f6;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] > label[data-checked="true"],
    section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) {
        background-color: #edf6f6;
        border-color: #cfe6e6;
    }

    /* Page headings */
    .page-eyebrow {
        font-size: 0.74rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #0d6e6e;
        margin-bottom: 6px;
    }
    .page-title {
        font-size: 1.95rem;
        font-weight: 700;
        color: #0f172a;
        letter-spacing: -0.03em;
        line-height: 1.15;
        margin: 0;
    }
    .page-desc {
        font-size: 0.94rem;
        color: #64748b;
        margin-top: 6px;
        margin-bottom: 24px;
    }

    /* Clean elevated metric cards */
    .kpi-card {
        background: #ffffff;
        border: 1px solid #e9edf1;
        border-radius: 14px;
        padding: 20px 22px;
        transition: border-color 0.2s ease, transform 0.2s ease;
    }
    .kpi-card:hover {
        border-color: #cbd5e1;
        transform: translateY(-1px);
    }
    .kpi-top {
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin-bottom: 10px;
    }
    .kpi-label {
        font-size: 0.80rem;
        color: #64748b;
        font-weight: 500;
    }
    .kpi-dot {
        width: 8px;
        height: 8px;
        border-radius: 999px;
    }
    .kpi-value {
        font-size: 2.1rem;
        font-weight: 700;
        color: #0f172a;
        letter-spacing: -0.03em;
        line-height: 1;
    }
    .kpi-caption {
        font-size: 0.76rem;
        color: #94a3b8;
        margin-top: 8px;
    }

    /* Soft content surface card */
    .surface-card {
        background: #ffffff;
        border: 1px solid #e9edf1;
        border-radius: 14px;
        padding: 20px 22px;
        margin-bottom: 18px;
    }
    .section-title {
        font-size: 1.02rem;
        font-weight: 600;
        color: #0f172a;
        letter-spacing: -0.015em;
        margin: 0 0 12px 0;
    }

    /* Subtle status pills */
    .pill {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 4px 10px;
        border-radius: 999px;
        font-size: 0.74rem;
        font-weight: 600;
        letter-spacing: 0.01em;
    }
    .pill-dot { width: 6px; height: 6px; border-radius: 999px; }
    .pill-completed { background: #ecfdf5; color: #047857; border: 1px solid #d1fae5; }
    .pill-completed .pill-dot { background: #10b981; }
    .pill-review { background: #fffbeb; color: #b45309; border: 1px solid #fde68a; }
    .pill-review .pill-dot { background: #f59e0b; }
    .pill-failed { background: #fef2f2; color: #b91c1c; border: 1px solid #fecaca; }
    .pill-failed .pill-dot { background: #ef4444; }
    .pill-uploaded { background: #f0f9ff; color: #0369a1; border: 1px solid #bae6fd; }
    .pill-uploaded .pill-dot { background: #0ea5e9; }
    .pill-neutral { background: #f1f5f9; color: #475569; border: 1px solid #e2e8f0; }

    /* System status chip in sidebar */
    .status-box {
        background: #f8fafb;
        border: 1px solid #e9edf1;
        border-radius: 12px;
        padding: 12px 14px;
        font-size: 0.80rem;
        color: #334155;
        line-height: 1.75;
    }
    .status-row {
        display: flex;
        justify-content: space-between;
        align-items: center;
    }
    .status-key { color: #64748b; }
    .status-val { font-weight: 600; color: #0f172a; }
    .status-ok { color: #059669; font-weight: 600; }
    .status-warn { color: #d97706; font-weight: 600; }

    /* Clean minimal buttons */
    .stButton > button[kind="primary"] {
        background: #0d6e6e;
        border: 1px solid #0d6e6e;
        border-radius: 10px;
        font-weight: 600;
        padding: 0.5rem 1.25rem;
        color: #ffffff;
    }
    .stButton > button[kind="primary"]:hover {
        background: #0f5656;
        border-color: #0f5656;
    }
    .stDownloadButton > button {
        border-radius: 10px;
        border: 1px solid #dde3e9;
        background: #ffffff;
        color: #0f172a;
        font-weight: 500;
    }
    .stDownloadButton > button:hover {
        border-color: #0d6e6e;
        color: #0d6e6e;
        background: #f4fafa;
    }

    /* Refine dataframes & inputs */
    div[data-testid="stDataFrame"] {
        border: 1px solid #e9edf1;
        border-radius: 12px;
        overflow: hidden;
        background: #ffffff;
    }
    div[data-testid="stFileUploader"] section {
        background: #ffffff;
        border: 1.5px dashed #cbd5e1;
        border-radius: 14px;
        padding: 1.4rem;
    }
    div[data-testid="stFileUploader"] section:hover {
        border-color: #0d6e6e;
    }
    .disclaimer-note {
        font-size: 0.72rem;
        color: #94a3b8;
        line-height: 1.5;
        margin-top: 12px;
    }

    /* Category progress bars */
    .cat-row {
        margin-bottom: 12px;
    }
    .cat-label-row {
        display: flex;
        justify-content: space-between;
        font-size: 0.82rem;
        margin-bottom: 5px;
        color: #334155;
        font-weight: 500;
    }
    .cat-track {
        height: 8px;
        border-radius: 999px;
        background: #edf2f6;
        overflow: hidden;
    }
    .cat-fill {
        height: 100%;
        border-radius: 999px;
        background: linear-gradient(90deg, #0d6e6e 0%, #149696 100%);
    }

    /* Detail meta chips */
    .meta-strip {
        display: grid;
        grid-template-columns: repeat(4, minmax(0, 1fr));
        gap: 12px;
        margin-bottom: 20px;
    }
    .meta-tile {
        background: #ffffff;
        border: 1px solid #e9edf1;
        border-radius: 12px;
        padding: 14px 16px;
    }
    .meta-tile-label {
        font-size: 0.72rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #94a3b8;
        margin-bottom: 6px;
    }
    .meta-tile-value {
        font-size: 0.96rem;
        font-weight: 600;
        color: #0f172a;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def api_get(path: str, params: dict[str, Any] | None = None) -> tuple[bool, Any]:
    """Perform a safe GET request against the FastAPI backend."""
    try:
        resp = requests.get(f"{API_BASE_URL}{path}", params=params, timeout=30)
        if resp.ok:
            return True, resp.json()
        detail = (
            resp.json().get("detail", resp.text)
            if resp.headers.get("content-type", "").startswith("application/json")
            else resp.text
        )
        return False, detail
    except requests.RequestException as exc:
        return False, f"Cannot reach backend API at {API_BASE_URL}: {exc}"


def api_get_bytes(path: str) -> tuple[bool, bytes | str]:
    """Fetch binary/file download content from the FastAPI backend."""
    try:
        resp = requests.get(f"{API_BASE_URL}{path}", timeout=30)
        if resp.ok:
            return True, resp.content
        return False, f"Download failed ({resp.status_code}): {resp.text}"
    except requests.RequestException as exc:
        return False, f"Cannot reach backend API: {exc}"


def pretty_type(doc_type: str | None) -> str:
    """Convert enum slug to clean human-readable label."""
    mapping = {
        "patient_information": "Patient Info",
        "medical_encounter": "Medical Encounter",
        "laboratory_report": "Lab Report",
        "insurance_document": "Insurance",
        "unknown": "Unknown",
    }
    return mapping.get(doc_type or "unknown", (doc_type or "unknown").replace("_", " ").title())


def status_pill(status: str) -> str:
    """Return minimal HTML pill badge for a processing status."""
    css = {
        "COMPLETED": "pill-completed",
        "NEEDS_REVIEW": "pill-review",
        "FAILED": "pill-failed",
        "UPLOADED": "pill-uploaded",
    }.get(status, "pill-neutral")
    label = status.replace("_", " ").title()
    return f'<span class="pill {css}"><span class="pill-dot"></span>{label}</span>'


def confidence_pill(level: str | None, score: float | None) -> str:
    """Return minimal HTML pill for heuristic confidence."""
    if score is None:
        return '<span class="pill pill-neutral">—</span>'
    css = {
        "HIGH": "pill-completed",
        "MEDIUM": "pill-review",
        "LOW": "pill-failed",
    }.get(level or "", "pill-neutral")
    return f'<span class="pill {css}"><span class="pill-dot"></span>{score:.2f} · {level or "N/A"}</span>'


def page_header(eyebrow: str, title: str, description: str) -> None:
    """Render a consistent minimal page header."""
    st.markdown(
        f"""
        <div class="page-eyebrow">{eyebrow}</div>
        <h1 class="page-title">{title}</h1>
        <p class="page-desc">{description}</p>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar() -> str:
    """Render sleek minimal sidebar navigation and live system status."""
    with st.sidebar:
        st.markdown(
            """
            <div class="brand-lockup">
                <div class="brand-dot">M</div>
                <div class="brand-title">MedDoc Intelligence</div>
            </div>
            <div class="brand-sub">Record Extraction & Validation</div>
            """,
            unsafe_allow_html=True,
        )

        page = st.radio(
            "Navigation",
            options=["Overview", "Upload", "Results", "Review"],
            label_visibility="collapsed",
            index=0,
        )

        st.markdown("<div style='height: 18px;'></div>", unsafe_allow_html=True)
        ok, health = api_get("/health")
        if ok:
            ocr_html = (
                '<span class="status-ok">Ready</span>'
                if health.get("tesseract_available")
                else '<span class="status-warn">Not installed</span>'
            )
            db_html = (
                '<span class="status-ok">Connected</span>'
                if health.get("database_ready")
                else '<span class="status-warn">Offline</span>'
            )
            llm_html = (
                f'<span class="status-ok">{health.get("llm_provider")}</span>'
                if health.get("llm_configured")
                else '<span class="status-val">Rule-based</span>'
            )
            st.markdown(
                f"""
                <div class="status-box">
                    <div class="status-row"><span class="status-key">API</span><span class="status-ok">Online</span></div>
                    <div class="status-row"><span class="status-key">Database</span>{db_html}</div>
                    <div class="status-row"><span class="status-key">Tesseract OCR</span>{ocr_html}</div>
                    <div class="status-row"><span class="status-key">Extractor</span>{llm_html}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                """
                <div class="status-box">
                    <div class="status-row"><span class="status-key">API</span><span class="status-warn">Offline</span></div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.caption(str(health))

        st.markdown(
            """
            <div class="disclaimer-note">
                Synthetic data only. Confidence scores are transparent heuristics,
                not calibrated probabilities. Not for clinical use.
            </div>
            """,
            unsafe_allow_html=True,
        )
    return page


def render_overview_page() -> None:
    """Render minimal overview KPIs, category distribution, and document history."""
    page_header(
        "Workspace Overview",
        "Medical Document Intelligence",
        "Automated extraction, Pydantic validation, and auditable review for synthetic medical and insurance records.",
    )

    ok_stats, stats = api_get("/documents/stats/summary")
    if not ok_stats:
        st.error(str(stats))
        return

    c1, c2, c3, c4 = st.columns(4)
    metrics = [
        (c1, "Total Documents", stats.get("total_documents", 0), "#0d6e6e", "Processed & stored"),
        (c2, "Completed", stats.get("completed_documents", 0), "#10b981", "Passed validation"),
        (c3, "Needs Review", stats.get("needs_review_documents", 0), "#f59e0b", "Flagged for verification"),
        (c4, "Failed", stats.get("failed_documents", 0), "#ef4444", "Requires attention"),
    ]
    for col, label, value, dot_color, caption in metrics:
        col.markdown(
            f"""
            <div class="kpi-card">
                <div class="kpi-top">
                    <span class="kpi-label">{label}</span>
                    <span class="kpi-dot" style="background:{dot_color};"></span>
                </div>
                <div class="kpi-value">{value}</div>
                <div class="kpi-caption">{caption}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height: 22px;'></div>", unsafe_allow_html=True)

    main_col, side_col = st.columns([2.7, 1.0], gap="large")

    with side_col:
        type_counts: dict[str, int] = stats.get("by_document_type", {}) or {}
        max_count = max(type_counts.values()) if type_counts else 1
        bars_html = ""
        for doc_type, count in sorted(type_counts.items(), key=lambda item: item[1], reverse=True):
            pct = max(12, int((count / max_count) * 100))
            bars_html += (
                f'<div class="cat-row">'
                f'<div class="cat-label-row"><span>{pretty_type(doc_type)}</span><span>{count}</span></div>'
                f'<div class="cat-track"><div class="cat-fill" style="width:{pct}%;"></div></div>'
                f'</div>'
            )
        if not bars_html:
            bars_html = '<div style="font-size:0.84rem;color:#94a3b8;">No documents processed yet.</div>'
        st.markdown(
            f"""
            <div class="surface-card">
                <div class="section-title">By Category</div>
                {bars_html}
            </div>
            """,
            unsafe_allow_html=True,
        )

    with main_col:
        f1, f2 = st.columns(2)
        status_filter = f1.selectbox(
            "Status",
            ["All", "COMPLETED", "NEEDS_REVIEW", "FAILED", "UPLOADED"],
        )
        type_filter = f2.selectbox(
            "Category",
            [
                "All",
                "patient_information",
                "medical_encounter",
                "laboratory_report",
                "insurance_document",
                "unknown",
            ],
            format_func=lambda v: "All Categories" if v == "All" else pretty_type(v),
        )

        params: dict[str, str] = {}
        if status_filter != "All":
            params["status"] = status_filter
        if type_filter != "All":
            params["document_type"] = type_filter

        ok_docs, payload = api_get("/documents", params=params)
        if not ok_docs:
            st.error(str(payload))
            return

        docs = payload.get("documents", [])
        if not docs:
            st.info("No matching documents yet. Upload a synthetic PDF or image in **Upload**.")
            return

        rows = [
            {
                "ID": d["document_id"],
                "File": d["original_filename"],
                "Category": pretty_type(d["document_type"]),
                "Status": d["processing_status"].replace("_", " ").title(),
                "Validation": d["validation_status"].title(),
            }
            for d in docs
        ]
        st.dataframe(
            pd.DataFrame(rows),
            use_container_width=True,
            hide_index=True,
            column_config={
                "ID": st.column_config.TextColumn("ID", width="small"),
                "File": st.column_config.TextColumn("File", width="medium"),
                "Category": st.column_config.TextColumn("Category", width="small"),
                "Status": st.column_config.TextColumn("Status", width="small"),
                "Validation": st.column_config.TextColumn("Validation", width="small"),
            },
        )


def render_upload_page() -> None:
    """Render minimal upload dropzone with instant processing option."""
    page_header(
        "Ingest",
        "Upload Document",
        "Drop a synthetic PDF, PNG, or JPG file to extract text, classify its category, and validate structured fields.",
    )

    col_left, col_right = st.columns([1.6, 1.0], gap="large")
    with col_left:
        uploaded_file = st.file_uploader(
            "Select PDF, PNG, or JPG",
            type=["pdf", "png", "jpg", "jpeg"],
            label_visibility="collapsed",
        )
        auto_process = st.toggle(
            "Process automatically after upload",
            value=True,
        )

        if uploaded_file is not None:
            st.caption(
                f"Ready: **{uploaded_file.name}** · {uploaded_file.size:,} bytes"
            )
            if st.button("Upload & Process" if auto_process else "Upload Document", type="primary"):
                with st.spinner("Processing document..."):
                    try:
                        files = {
                            "file": (
                                uploaded_file.name,
                                uploaded_file.getvalue(),
                                uploaded_file.type or "application/octet-stream",
                            )
                        }
                        resp = requests.post(
                            f"{API_BASE_URL}/documents/upload",
                            params={"auto_process": str(auto_process).lower()},
                            files=files,
                            timeout=60,
                        )
                        if resp.ok:
                            data = resp.json()
                            st.session_state["selected_document_id"] = data["document_id"]
                            st.success(f"**{data['document_id']}** — {data['message']}")
                            st.markdown(status_pill(data["processing_status"]), unsafe_allow_html=True)
                        else:
                            detail = resp.json().get("detail", resp.text)
                            st.error(f"Upload failed: {detail}")
                    except requests.RequestException as exc:
                        st.error(f"Request failed: {exc}")

    with col_right:
        st.markdown(
            """
            <div class="surface-card">
                <div class="section-title">Supported Categories</div>
                <div style="font-size:0.86rem;color:#475569;line-height:1.55;display:grid;gap:10px;">
                    <div style="display:flex;gap:8px;"><span style="color:#0d6e6e;font-weight:700;">•</span><span><strong>Patient Info</strong> — demographics &amp; contact</span></div>
                    <div style="display:flex;gap:8px;"><span style="color:#0d6e6e;font-weight:700;">•</span><span><strong>Medical Encounter</strong> — visit, diagnosis &amp; plan</span></div>
                    <div style="display:flex;gap:8px;"><span style="color:#0d6e6e;font-weight:700;">•</span><span><strong>Lab Report</strong> — test, numeric result &amp; unit</span></div>
                    <div style="display:flex;gap:8px;"><span style="color:#0d6e6e;font-weight:700;">•</span><span><strong>Insurance</strong> — policy, claim &amp; coverage</span></div>
                </div>
                <div style="margin-top:14px;padding-top:12px;border-top:1px solid #edf2f6;font-size:0.78rem;color:#94a3b8;">
                    Files are validated by extension, MIME type, magic bytes, and size limit.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def _select_document(label: str = "Document") -> str | None:
    ok, payload = api_get("/documents")
    if not ok:
        st.error(str(payload))
        return None
    docs = payload.get("documents", [])
    if not docs:
        st.info("No documents uploaded yet. Visit **Upload** to get started.")
        return None

    options = [d["document_id"] for d in docs]
    labels = {
        d["document_id"]: f"{d['document_id']}  ·  {d['original_filename']}  ({d['processing_status'].replace('_', ' ').title()})"
        for d in docs
    }
    default_id = st.session_state.get("selected_document_id")
    default_index = options.index(default_id) if default_id in options else 0

    selected = st.selectbox(
        label,
        options=options,
        index=default_index,
        format_func=lambda doc_id: labels[doc_id],
    )
    st.session_state["selected_document_id"] = selected
    return selected


def render_results_page() -> None:
    """Display clean structured extraction results, evidence, validation, and exports."""
    page_header(
        "Extraction",
        "Structured Results",
        "Inspect validated JSON fields, source text evidence, heuristic confidence scores, and download exports.",
    )

    doc_id = _select_document("Select Document")
    if not doc_id:
        return

    ok, doc = api_get(f"/documents/{doc_id}")
    if not ok:
        st.error(str(doc))
        return

    st.markdown(
        f"""
        <div class="meta-strip">
            <div class="meta-tile">
                <div class="meta-tile-label">Category</div>
                <div class="meta-tile-value">{pretty_type(doc.get("document_type"))}</div>
            </div>
            <div class="meta-tile">
                <div class="meta-tile-label">Status</div>
                <div class="meta-tile-value">{status_pill(doc.get("processing_status", "UPLOADED"))}</div>
            </div>
            <div class="meta-tile">
                <div class="meta-tile-label">Validation</div>
                <div class="meta-tile-value">{doc.get("validation_status", "UNKNOWN").title()}</div>
            </div>
            <div class="meta-tile">
                <div class="meta-tile-label">Source</div>
                <div class="meta-tile-value">{(doc.get("extraction_source") or "—").replace("_", " ").title()}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if doc.get("error_message"):
        st.warning(doc["error_message"])

    if doc.get("processing_status") == "UPLOADED":
        if st.button("Process Document", type="primary"):
            with st.spinner("Running extraction pipeline..."):
                resp = requests.post(f"{API_BASE_URL}/documents/{doc_id}/process", timeout=60)
                if resp.ok:
                    st.rerun()
                else:
                    st.error(resp.text)
        return

    # Minimal export bar
    e1, e2, _spacer = st.columns([1, 1, 2.2])
    ok_json, json_bytes = api_get_bytes(f"/documents/{doc_id}/export/json")
    if ok_json:
        e1.download_button(
            "Download JSON",
            data=json_bytes,
            file_name=f"{doc_id}.json",
            mime="application/json",
            use_container_width=True,
        )
    ok_csv, csv_bytes = api_get_bytes(f"/documents/{doc_id}/export/csv")
    if ok_csv:
        e2.download_button(
            "Download CSV",
            data=csv_bytes,
            file_name=f"{doc_id}.csv",
            mime="text/csv",
            use_container_width=True,
        )

    st.markdown("<div style='height: 14px;'></div>", unsafe_allow_html=True)

    tab_fields, tab_checks, tab_json, tab_text = st.tabs(
        ["Extracted Fields", "Validation & Missing", "JSON Payload", "Raw Text"]
    )

    with tab_fields:
        extracted = doc.get("extracted_data") or {}
        confidences = doc.get("field_confidence") or {}
        levels = doc.get("confidence_levels") or {}
        evidence = doc.get("field_evidence") or {}
        if extracted:
            rows = []
            for field_name, value in extracted.items():
                ev = evidence.get(field_name) or {}
                rows.append(
                    {
                        "Field": field_name.replace("_", " ").title(),
                        "Value": "—" if value is None else str(value),
                        "Score": confidences.get(field_name),
                        "Tier": levels.get(field_name, "—"),
                        "Page": ev.get("page_number") or "—",
                        "Source Evidence": ev.get("source_text") or "—",
                    }
                )
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        else:
            st.info("No structured fields extracted.")

    with tab_checks:
        m1, m2 = st.columns(2, gap="large")
        with m1:
            missing_req = doc.get("missing_fields") or []
            missing_opt = doc.get("missing_optional_fields") or []
            if missing_req:
                st.error(f"Missing required: {', '.join(missing_req)}")
            else:
                st.success("All required fields present.")
            if missing_opt:
                st.caption(f"Optional fields absent: {', '.join(missing_opt)}")
        with m2:
            errors = doc.get("validation_errors") or []
            if errors:
                for err in errors:
                    st.warning(f"**{err.get('field')}** — {err.get('message')}")
            else:
                st.success("No validation errors.")

    with tab_json:
        st.json(
            {
                "document_id": doc["document_id"],
                "document_type": doc["document_type"],
                "processing_status": doc["processing_status"],
                "extracted_data": doc["extracted_data"],
                "missing_fields": doc["missing_fields"],
                "validation_errors": doc["validation_errors"],
                "field_confidence": doc["field_confidence"],
                "review_required": doc["review_required"],
            }
        )

    with tab_text:
        st.text_area(
            "Extracted Text",
            doc.get("raw_text") or "",
            height=280,
            disabled=True,
            label_visibility="collapsed",
        )


def render_review_page() -> None:
    """Render minimal side-by-side human review editor with immutable audit history."""
    page_header(
        "Human-in-the-Loop",
        "Review & Audit",
        "Verify flagged values, apply corrections, and sign off. Original extracted data is always preserved.",
    )

    doc_id = _select_document("Select Document to Review")
    if not doc_id:
        return

    ok, doc = api_get(f"/documents/{doc_id}")
    if not ok:
        st.error(str(doc))
        return

    st.markdown(
        f"{status_pill(doc['processing_status'])} &nbsp;&nbsp; "
        f"<span class='pill pill-neutral'>{doc['review_status'].replace('_', ' ').title()}</span> &nbsp;&nbsp; "
        f"<span class='pill pill-neutral'>{pretty_type(doc['document_type'])}</span>",
        unsafe_allow_html=True,
    )
    st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)

    if doc.get("missing_fields"):
        st.error(f"Missing required: {', '.join(doc['missing_fields'])}")
    if doc.get("validation_errors"):
        for err in doc["validation_errors"]:
            st.warning(f"**{err['field']}**: {err['message']}")

    extracted = doc.get("extracted_data") or {}
    original = doc.get("original_extracted_data") or {}
    confidences = doc.get("field_confidence") or {}
    levels = doc.get("confidence_levels") or {}

    if not extracted:
        st.info("No editable fields available for this document.")
        return

    with st.form(key=f"review_form_{doc_id}"):
        edited_values: dict[str, Any] = {}
        for field_name, current_val in extracted.items():
            c1, c2, c3 = st.columns([2.2, 1.1, 1.0])
            with c1:
                edited_values[field_name] = st.text_input(
                    label=field_name.replace("_", " ").title(),
                    value="" if current_val is None else str(current_val),
                    key=f"{doc_id}_{field_name}",
                )
            with c2:
                st.markdown(
                    f"<div style='font-size:0.72rem;color:#94a3b8;margin-top:6px;'>ORIGINAL</div>"
                    f"<div style='font-size:0.84rem;color:#475569;margin-top:5px;'>{original.get(field_name) if original.get(field_name) is not None else '—'}</div>",
                    unsafe_allow_html=True,
                )
            with c3:
                st.markdown(
                    f"<div style='font-size:0.72rem;color:#94a3b8;margin-top:6px;margin-bottom:4px;'>CONFIDENCE</div>"
                    f"{confidence_pill(levels.get(field_name), confidences.get(field_name))}",
                    unsafe_allow_html=True,
                )

        st.divider()
        r1, r2 = st.columns([1, 2])
        reviewer = r1.text_input("Reviewer", value=doc.get("reviewed_by") or "reviewer")
        notes = r2.text_input("Notes", value=doc.get("reviewer_notes") or "", placeholder="Optional review note")
        mark_reviewed = st.checkbox("Mark document as reviewed", value=True)

        if st.form_submit_button("Save Corrections", type="primary"):
            payload = {
                "corrections": edited_values,
                "reviewer": reviewer or "reviewer",
                "notes": notes or None,
                "mark_reviewed": mark_reviewed,
            }
            try:
                resp = requests.patch(
                    f"{API_BASE_URL}/documents/{doc_id}/review",
                    json=payload,
                    timeout=30,
                )
                if resp.ok:
                    st.success("Corrections saved and logged in audit trail.")
                    st.rerun()
                else:
                    st.error(f"Failed to save review: {resp.text}")
            except requests.RequestException as exc:
                st.error(f"Request failed: {exc}")

    st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)
    st.markdown('<div class="section-title">Audit Trail</div>', unsafe_allow_html=True)
    ok_audit, audit_entries = api_get(f"/documents/{doc_id}/audit")
    if ok_audit and audit_entries:
        st.dataframe(pd.DataFrame(audit_entries), use_container_width=True, hide_index=True)
    else:
        st.caption("No corrections recorded yet for this document.")


def main() -> None:
    page = render_sidebar()
    if page == "Overview":
        render_overview_page()
    elif page == "Upload":
        render_upload_page()
    elif page == "Results":
        render_results_page()
    elif page == "Review":
        render_review_page()


if __name__ == "__main__":
    main()
