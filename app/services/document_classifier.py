"""Rule-based document classifier with optional LLM-assisted fallback."""

from __future__ import annotations

from dataclasses import dataclass

from app.models.common import DocumentType
from app.services.llm_service import LLMService


@dataclass(frozen=True)
class ClassificationResult:
    """Result of classifying a document into a supported category."""

    document_type: DocumentType
    confidence: float
    method: str  # rule_based | llm
    matched_keywords: list[str]


_CATEGORY_KEYWORDS: dict[DocumentType, list[tuple[str, float]]] = {
    DocumentType.PATIENT_INFORMATION: [
        ("patient information", 3.0),
        ("patient registration", 3.0),
        ("demographics", 2.5),
        ("patient id", 1.8),
        ("date of birth", 2.0),
        ("dob", 1.2),
        ("gender", 1.2),
        ("phone", 1.0),
        ("address", 1.0),
        ("emergency contact", 1.5),
    ],
    DocumentType.MEDICAL_ENCOUNTER: [
        ("encounter report", 3.0),
        ("medical encounter", 3.0),
        ("clinical encounter", 3.0),
        ("office visit", 2.2),
        ("encounter id", 2.5),
        ("chief complaint", 2.8),
        ("diagnosis", 2.4),
        ("treatment plan", 2.4),
        ("clinical notes", 2.2),
        ("provider name", 1.8),
        ("attending physician", 1.8),
        ("assessment", 1.0),
    ],
    DocumentType.LABORATORY_REPORT: [
        ("laboratory report", 3.5),
        ("lab report", 3.5),
        ("diagnostic lab", 2.5),
        ("lab id", 2.5),
        ("specimen", 2.0),
        ("test name", 2.4),
        ("test result", 2.4),
        ("reference range", 2.8),
        ("unit", 1.2),
        ("hemoglobin", 2.0),
        ("glucose", 1.8),
        ("cholesterol", 1.8),
        ("wbc", 1.5),
        ("platelets", 1.5),
    ],
    DocumentType.INSURANCE_DOCUMENT: [
        ("insurance document", 3.0),
        ("insurance claim", 3.5),
        ("explanation of benefits", 3.5),
        ("insurance provider", 2.8),
        ("member id", 2.8),
        ("policy number", 2.8),
        ("claim number", 2.8),
        ("claim amount", 2.6),
        ("coverage details", 2.4),
        ("service date", 2.0),
        ("payer", 1.8),
        ("deductible", 1.5),
    ],
}


class DocumentClassifierService:
    """Classifies documents into medical/insurance categories using keyword scoring."""

    def __init__(self, llm_service: LLMService | None = None) -> None:
        self.llm_service = llm_service

    def classify(self, text: str) -> ClassificationResult:
        """Classify extracted document text into a ``DocumentType``."""
        lowered = (text or "").lower()
        if not lowered.strip():
            return ClassificationResult(
                document_type=DocumentType.UNKNOWN,
                confidence=0.0,
                method="rule_based",
                matched_keywords=[],
            )

        scores: dict[DocumentType, float] = {}
        matches: dict[DocumentType, list[str]] = {}

        for doc_type, weighted_keywords in _CATEGORY_KEYWORDS.items():
            total = 0.0
            found: list[str] = []
            for keyword, weight in weighted_keywords:
                if keyword in lowered:
                    total += weight
                    found.append(keyword)
            scores[doc_type] = total
            matches[doc_type] = found

        ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
        best_type, best_score = ranked[0]
        second_score = ranked[1][1] if len(ranked) > 1 else 0.0

        # If rule-based score is weak or ambiguous, try optional LLM classification
        if best_score < 3.0 or (best_score - second_score) < 1.2:
            if self.llm_service is not None:
                llm_guess = self.llm_service.classify_document(text)
                if llm_guess is not None:
                    llm_type, llm_conf = llm_guess
                    return ClassificationResult(
                        document_type=llm_type,
                        confidence=round(llm_conf, 2),
                        method="llm",
                        matched_keywords=matches.get(llm_type, []),
                    )

        if best_score < 2.2:
            return ClassificationResult(
                document_type=DocumentType.UNKNOWN,
                confidence=round(min(0.45, best_score / 6.0), 2),
                method="rule_based",
                matched_keywords=matches.get(best_type, []),
            )

        # Heuristic confidence based on strength and separation from runner-up
        margin = best_score - second_score
        strength = min(1.0, best_score / 9.0)
        separation = min(1.0, margin / 4.0)
        confidence = round(max(0.50, min(0.98, 0.55 * strength + 0.45 * separation + 0.15)), 2)

        return ClassificationResult(
            document_type=best_type,
            confidence=confidence,
            method="rule_based",
            matched_keywords=matches[best_type],
        )
