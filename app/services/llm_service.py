"""Provider-independent optional LLM service (OpenAI-compatible & Azure OpenAI)."""

from __future__ import annotations

import json
import re
from typing import Any

import httpx

from app.core.config import Settings
from app.core.logging import get_logger
from app.models.common import DocumentType

logger = get_logger(__name__)

_DOCUMENT_FIELDS_GUIDE: dict[DocumentType, list[str]] = {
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


def _strip_markdown_fences(content: str) -> str:
    """Remove optional ```json ... ``` fences around LLM responses."""
    cleaned = content.strip()
    match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return cleaned


class LLMService:
    """Optional LLM client for classification and structured JSON extraction.

    The core application never calls this service unless explicitly enabled and
    configured via environment variables. Malformed outputs and API errors fail
    safely and fall back to the rule-based engine.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def is_available(self) -> bool:
        """Return True when an LLM provider is configured with credentials."""
        return self.settings.llm_is_configured

    def _build_request(self, messages: list[dict[str, str]]) -> tuple[str, dict[str, str], dict[str, Any]]:
        """Build HTTP URL, headers, and JSON body for the configured provider."""
        if self.settings.llm_provider == "azure_openai":
            endpoint = self.settings.azure_openai_endpoint.rstrip("/")
            deployment = self.settings.azure_openai_deployment
            api_version = self.settings.azure_openai_api_version
            url = f"{endpoint}/openai/deployments/{deployment}/chat/completions?api-version={api_version}"
            headers = {
                "Content-Type": "application/json",
                "api-key": self.settings.llm_api_key,
            }
            payload: dict[str, Any] = {
                "messages": messages,
                "temperature": 0,
                "response_format": {"type": "json_object"},
            }
            return url, headers, payload

        base_url = self.settings.llm_base_url.rstrip("/")
        url = f"{base_url}/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.settings.llm_api_key}",
        }
        payload = {
            "model": self.settings.llm_model,
            "messages": messages,
            "temperature": 0,
            "response_format": {"type": "json_object"},
        }
        return url, headers, payload

    def _call_json_completion(self, system_prompt: str, user_prompt: str) -> dict[str, Any] | None:
        """Invoke chat completion endpoint and safely parse a JSON object response."""
        if not self.is_available:
            return None

        url, headers, payload = self._build_request(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
        )

        try:
            with httpx.Client(timeout=self.settings.llm_timeout_seconds) as client:
                response = client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                body = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("LLM request failed safely; falling back to rule-based logic: %s", exc)
            return None

        try:
            raw_content = body["choices"][0]["message"]["content"]
            parsed = json.loads(_strip_markdown_fences(raw_content))
            if isinstance(parsed, dict):
                return parsed
            logger.warning("LLM returned non-object JSON payload; ignoring.")
            return None
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            logger.warning("LLM returned malformed JSON; ignoring safely: %s", exc)
            return None

    def classify_document(self, text: str) -> tuple[DocumentType, float] | None:
        """Classify a document using the configured LLM when explicitly enabled."""
        if not (self.is_available and self.settings.llm_enable_classification):
            return None

        system_prompt = (
            "You classify synthetic medical and insurance documents. "
            "Respond strictly with JSON containing keys 'document_type' and 'confidence'. "
            "Valid document_type values: patient_information, medical_encounter, "
            "laboratory_report, insurance_document, unknown. "
            "Confidence must be a float between 0.0 and 1.0."
        )
        user_prompt = f"Classify this document text:\n\n{text[:4000]}"
        result = self._call_json_completion(system_prompt, user_prompt)
        if not result:
            return None

        raw_type = str(result.get("document_type", "unknown")).strip().lower()
        try:
            doc_type = DocumentType(raw_type)
        except ValueError:
            return None

        try:
            confidence = max(0.0, min(1.0, float(result.get("confidence", 0.5))))
        except (TypeError, ValueError):
            confidence = 0.5
        return doc_type, confidence

    def extract_fields(self, text: str, document_type: DocumentType) -> dict[str, Any] | None:
        """Extract structured fields for ``document_type`` without inventing missing facts."""
        if not (self.is_available and self.settings.llm_enable_extraction):
            return None

        fields = _DOCUMENT_FIELDS_GUIDE.get(document_type)
        if not fields:
            return None

        field_list = ", ".join(fields)
        system_prompt = (
            "You extract structured data from synthetic medical and insurance documents. "
            "Return ONLY a JSON object with these exact keys: "
            f"{field_list}. "
            "For any field not explicitly stated in the text, return null. "
            "NEVER invent, guess, or infer missing patient, clinical, or financial information. "
            "Return dates in YYYY-MM-DD format when unambiguous, otherwise return the exact text."
        )
        user_prompt = f"Document category: {document_type.value}\n\nDocument text:\n{text[:6000]}"
        result = self._call_json_completion(system_prompt, user_prompt)
        if not result:
            return None

        # Only keep allowed keys so the LLM cannot pollute the structured output
        return {field: result.get(field) for field in fields}
