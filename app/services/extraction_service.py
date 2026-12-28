"""Modular rule-based and optional LLM-assisted structured field extraction."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.models.common import DocumentType, FieldEvidence, PageExtraction
from app.services.llm_service import LLMService
from app.utils.text_utils import clean_field_value, normalize_phone, parse_date_string, parse_numeric_value

# Ordered schema field lists for every document category
DOCUMENT_FIELDS: dict[DocumentType, list[str]] = {
    DocumentType.PATIENT_INFORMATION: [
        "patient_name",
        "patient_id",
        "date_of_birth",
        "gender",
        "phone_number",
        "address",
    ],
    DocumentType.MEDICAL_ENCOUNTER: [
        "patient_name",
        "encounter_id",
        "provider_name",
        "encounter_date",
        "chief_complaint",
        "diagnosis",
        "treatment_plan",
        "clinical_notes",
    ],
    DocumentType.LABORATORY_REPORT: [
        "patient_name",
        "lab_id",
        "test_name",
        "test_result",
        "reference_range",
        "unit",
        "test_date",
    ],
    DocumentType.INSURANCE_DOCUMENT: [
        "insurance_provider",
        "member_id",
        "policy_number",
        "claim_number",
        "patient_name",
        "coverage_details",
        "claim_amount",
        "service_date",
    ],
}

# Field label regexes — ordered from most specific to more general
_FIELD_LABELS: dict[DocumentType, dict[str, list[str]]] = {
    DocumentType.PATIENT_INFORMATION: {
        "patient_name": [r"patient\s*name", r"full\s*name", r"name"],
        "patient_id": [r"patient\s*id", r"medical\s*record\s*(?:no|number|#)", r"mrn"],
        "date_of_birth": [r"date\s*of\s*birth", r"birth\s*date", r"dob"],
        "gender": [r"gender", r"sex"],
        "phone_number": [r"phone\s*number", r"phone", r"telephone", r"contact\s*number", r"tel", r"mobile"],
        "address": [r"mailing\s*address", r"home\s*address", r"residential\s*address", r"address"],
    },
    DocumentType.MEDICAL_ENCOUNTER: {
        "patient_name": [r"patient\s*name", r"patient"],
        "encounter_id": [r"encounter\s*id", r"visit\s*id", r"encounter\s*(?:no|number|#)"],
        "provider_name": [r"provider\s*name", r"attending\s*physician", r"attending\s*provider", r"physician", r"provider", r"doctor"],
        "encounter_date": [r"encounter\s*date", r"date\s*of\s*service", r"visit\s*date", r"date\s*of\s*visit", r"dos"],
        "chief_complaint": [r"chief\s*complaint", r"reason\s*for\s*visit", r"presenting\s*complaint"],
        "diagnosis": [r"primary\s*diagnosis", r"diagnosis", r"dx"],
        "treatment_plan": [r"treatment\s*plan", r"plan\s*of\s*care", r"plan", r"recommended\s*treatment"],
        "clinical_notes": [r"clinical\s*notes", r"progress\s*notes", r"notes", r"summary"],
    },
    DocumentType.LABORATORY_REPORT: {
        "patient_name": [r"patient\s*name", r"patient"],
        "lab_id": [r"lab\s*id", r"laboratory\s*id", r"specimen\s*id", r"accession\s*(?:no|number|id)", r"order\s*id"],
        "test_name": [r"test\s*name", r"analyte", r"assay", r"panel\s*test", r"test"],
        "test_result": [r"test\s*result", r"result\s*value", r"result", r"value"],
        "reference_range": [r"reference\s*range", r"normal\s*range", r"ref\.?\s*range", r"ref\.?\s*interval"],
        "unit": [r"units?", r"uom"],
        "test_date": [r"test\s*date", r"collection\s*date", r"date\s*collected", r"report\s*date", r"date\s*of\s*test"],
    },
    DocumentType.INSURANCE_DOCUMENT: {
        "insurance_provider": [r"insurance\s*provider", r"insurance\s*company", r"insurer", r"payer\s*name", r"payer", r"carrier"],
        "member_id": [r"member\s*id", r"subscriber\s*id", r"member\s*(?:no|number|#)"],
        "policy_number": [r"policy\s*number", r"policy\s*(?:no|id|#)", r"plan\s*number"],
        "claim_number": [r"claim\s*number", r"claim\s*(?:no|id|#)", r"reference\s*(?:no|number)"],
        "patient_name": [r"patient\s*name", r"insured\s*name", r"member\s*name", r"patient"],
        "coverage_details": [r"coverage\s*details", r"coverage\s*summary", r"plan\s*type", r"coverage", r"benefit\s*summary"],
        "claim_amount": [r"claim\s*amount", r"total\s*claimed", r"billed\s*amount", r"amount\s*claimed", r"amount"],
        "service_date": [r"service\s*date", r"date\s*of\s*service", r"dos"],
    },
}

_DATE_FIELDS = {"date_of_birth", "encounter_date", "test_date", "service_date"}
_NUMERIC_FIELDS = {"test_result", "claim_amount"}
_MULTILINE_FIELDS = {"clinical_notes", "treatment_plan", "address", "coverage_details", "chief_complaint"}
_FOOTER_STOP_RE = re.compile(
    r"^(?:electronically\s+signed|disclaimer|synthetic\s+(?:test\s+)?data|synthetic\s+scanned|page\s+\d+|confidential|end\s+of\s+report|this\s+is\s+a\s+fictional|notice:)",
    re.IGNORECASE,
)


@dataclass
class ExtractionResult:
    """Structured extraction output with raw values, evidence, and match quality."""

    extracted_data: dict[str, Any] = field(default_factory=dict)
    field_evidence: dict[str, FieldEvidence] = field(default_factory=dict)
    match_quality: dict[str, float] = field(default_factory=dict)
    normalization_issues: dict[str, str] = field(default_factory=dict)


class ExtractionService:
    """Extracts structured fields from document text while preserving source evidence."""

    def __init__(self, llm_service: LLMService | None = None) -> None:
        self.llm_service = llm_service

    def extract(
        self,
        *,
        document_type: DocumentType,
        full_text: str,
        page_extractions: list[PageExtraction],
    ) -> ExtractionResult:
        """Extract all schema fields for ``document_type`` without inventing values."""
        fields = DOCUMENT_FIELDS.get(document_type, [])
        if not fields:
            return ExtractionResult()

        result = ExtractionResult(extracted_data={f: None for f in fields})
        label_map = _FIELD_LABELS[document_type]
        known_label_patterns = [
            pat for patterns in label_map.values() for pat in patterns
        ]

        # 1. Rule-based extraction across pages to retain exact page numbers and source lines
        for field_name in fields:
            match = self._extract_field_from_pages(
                field_name=field_name,
                label_patterns=label_map[field_name],
                all_label_patterns=known_label_patterns,
                page_extractions=page_extractions,
            )
            if match is not None:
                raw_val, page_num, source_line, quality = match
                result.extracted_data[field_name] = raw_val
                result.field_evidence[field_name] = FieldEvidence(
                    page_number=page_num,
                    source_text=source_line,
                    extraction_method="rule_based",
                    raw_value=raw_val,
                )
                result.match_quality[field_name] = quality

        # 2. Special handling for compact lab result lines (e.g., "Test Result: 13.5 g/dL")
        if document_type == DocumentType.LABORATORY_REPORT:
            self._refine_lab_result_and_unit(result)

        # 3. Optional LLM-assisted extraction strictly for missing fields (never overwrites strong hits)
        if self.llm_service is not None and self.llm_service.is_available:
            missing_before_llm = [
                f for f in fields if result.extracted_data.get(f) is None
            ]
            if missing_before_llm:
                llm_payload = self.llm_service.extract_fields(full_text, document_type)
                if llm_payload:
                    self._merge_llm_fields(
                        result=result,
                        llm_payload=llm_payload,
                        missing_fields=missing_before_llm,
                        full_text=full_text,
                        page_extractions=page_extractions,
                    )

        # 4. Normalize dates, numeric values, and phone strings transparently
        self._normalize_fields(result)
        return result

    def _extract_field_from_pages(
        self,
        *,
        field_name: str,
        label_patterns: list[str],
        all_label_patterns: list[str],
        page_extractions: list[PageExtraction],
    ) -> tuple[str, int, str, float] | None:
        """Search pages in order for the strongest label-value match for ``field_name``."""
        any_label_re = re.compile(
            r"^\s*(?:" + "|".join(all_label_patterns) + r")\s*[:\-–=]\s*",
            re.IGNORECASE,
        )

        # Try labels in specificity order across all pages
        for rank, label_pat in enumerate(label_patterns):
            line_re = re.compile(
                rf"^\s*(?:{label_pat})\s*[:\-–=]\s*(.*)$",
                re.IGNORECASE,
            )
            inline_re = re.compile(
                rf"(?<![A-Za-z0-9])(?:{label_pat})\s*[:\-–=]\s*([^\n|]+)",
                re.IGNORECASE,
            )

            for page in page_extractions:
                lines = [ln.strip() for ln in page.text.split("\n")]
                for idx, line in enumerate(lines):
                    if not line:
                        continue
                    match = line_re.match(line)
                    if match:
                        raw_after_label = match.group(1).strip()
                        # For pipe-delimited multi-column lines, keep only this field's segment
                        if "|" in raw_after_label and field_name not in _MULTILINE_FIELDS:
                            value_part = raw_after_label.split("|", 1)[0].strip()
                            is_inline_multi = True
                        else:
                            value_part = raw_after_label
                            is_inline_multi = False
                        source_lines = [line]

                        # Handle label on its own line (e.g., "Clinical Notes:\nPatient advised...")
                        if not value_part and not is_inline_multi and idx + 1 < len(lines):
                            next_line = lines[idx + 1]
                            if next_line and not any_label_re.match(next_line) and not _FOOTER_STOP_RE.match(next_line):
                                value_part = next_line
                                source_lines.append(next_line)
                                idx += 1

                        # Collect continuation lines for multi-line clinical/address fields
                        if field_name in _MULTILINE_FIELDS and value_part and not is_inline_multi:
                            look_idx = idx + 1
                            while look_idx < len(lines) and len(source_lines) < 5:
                                cont = lines[look_idx]
                                if not cont or any_label_re.match(cont) or _FOOTER_STOP_RE.match(cont):
                                    break
                                # Stop if a standalone "ALL CAPS HEADER" appears
                                if len(cont) <= 45 and cont.isupper() and any(ch.isalpha() for ch in cont):
                                    break
                                value_part = f"{value_part} {cont}"
                                source_lines.append(cont)
                                look_idx += 1

                        cleaned = clean_field_value(value_part)
                        if cleaned is not None:
                            quality = max(0.75, 0.96 - (rank * 0.05))
                            return cleaned, page.page_number, " | ".join(source_lines), quality

                    # Check pipe-separated or two-column inline labels (e.g. "DOB: 1985-04-12 | Gender: F")
                    if "|" in line or line.count(":") >= 2:
                        inline_match = inline_re.search(line)
                        if inline_match:
                            cleaned = clean_field_value(inline_match.group(1))
                            if cleaned is not None:
                                # Trim if another known label appears without a pipe
                                quality = max(0.70, 0.90 - (rank * 0.05))
                                return cleaned, page.page_number, line, quality

        return None

    @staticmethod
    def _refine_lab_result_and_unit(result: ExtractionResult) -> None:
        """Split combined laboratory values like ``13.5 g/dL`` when unit is absent."""
        raw_val = result.extracted_data.get("test_result")
        if raw_val is None or not isinstance(raw_val, str):
            return
        match = re.match(r"^\s*([<>≤≥]?\s*-?\d+(?:,\d{3})*(?:\.\d+)?)\s+([A-Za-z%/µμ][A-Za-z0-9/^%µμ.\-]*)\s*$", raw_val)
        if not match:
            return
        number_part, unit_part = match.group(1).strip(), match.group(2).strip()
        result.extracted_data["test_result"] = number_part
        if result.extracted_data.get("unit") is None:
            result.extracted_data["unit"] = unit_part
            ev = result.field_evidence.get("test_result")
            if ev is not None:
                result.field_evidence["unit"] = FieldEvidence(
                    page_number=ev.page_number,
                    source_text=ev.source_text,
                    extraction_method="rule_based",
                    raw_value=unit_part,
                )
                result.match_quality["unit"] = 0.88

    @staticmethod
    def _merge_llm_fields(
        *,
        result: ExtractionResult,
        llm_payload: dict[str, Any],
        missing_fields: list[str],
        full_text: str,
        page_extractions: list[PageExtraction],
    ) -> None:
        """Merge LLM-extracted values only when grounded in source text."""
        lowered_full = full_text.lower()
        for field_name in missing_fields:
            candidate = llm_payload.get(field_name)
            if candidate is None:
                continue
            cleaned = clean_field_value(str(candidate))
            if cleaned is None:
                continue

            # Grounding guard: verify value substring exists in document text to prevent hallucinations
            snippet_token = cleaned.lower()[:24]
            page_num: int | None = None
            source_text: str | None = None
            grounded = snippet_token in lowered_full
            if grounded:
                for page in page_extractions:
                    if snippet_token in page.text.lower():
                        page_num = page.page_number
                        for line in page.text.split("\n"):
                            if snippet_token in line.lower():
                                source_text = line.strip()
                                break
                        break
            else:
                # Reject ungrounded LLM guesses completely
                continue

            result.extracted_data[field_name] = cleaned
            result.field_evidence[field_name] = FieldEvidence(
                page_number=page_num,
                source_text=source_text,
                extraction_method="llm",
                raw_value=cleaned,
            )
            result.match_quality[field_name] = 0.82

    @staticmethod
    def _normalize_fields(result: ExtractionResult) -> None:
        """Normalize dates, numeric values, and phone numbers while recording issues."""
        for field_name, value in list(result.extracted_data.items()):
            if value is None:
                continue

            if field_name in _DATE_FIELDS:
                normalized, is_valid, err = parse_date_string(str(value))
                result.extracted_data[field_name] = normalized
                if not is_valid and err:
                    result.normalization_issues[field_name] = err

            elif field_name in _NUMERIC_FIELDS:
                numeric, is_valid, err = parse_numeric_value(value)
                if is_valid and numeric is not None:
                    result.extracted_data[field_name] = numeric
                else:
                    # Keep original string so validation layer reports exact offending value
                    if err:
                        result.normalization_issues[field_name] = err

            elif field_name == "phone_number":
                result.extracted_data[field_name] = normalize_phone(str(value))
