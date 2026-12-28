"""Transparent heuristic confidence scoring for extracted document fields.

NOTE: Scores produced by this module are transparent rule-based heuristics
between 0.0 and 1.0, NOT statistically calibrated probabilities.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.core.config import Settings
from app.models.common import ConfidenceLevel, FieldEvidence, PageExtraction, ProcessingStatus
from app.services.validation_service import ValidationResult


@dataclass(frozen=True)
class ConfidenceAssessment:
    """Per-field heuristic confidence scores, levels, and review decision."""

    field_confidence: dict[str, float]
    confidence_levels: dict[str, ConfidenceLevel]
    review_required: bool
    recommended_status: ProcessingStatus


class ConfidenceService:
    """Computes explainable confidence scores from extraction and validation signals."""

    def __init__(self, settings: Settings) -> None:
        self.high_threshold = settings.confidence_high_threshold
        self.medium_threshold = settings.confidence_medium_threshold

    def score_level(self, score: float) -> ConfidenceLevel:
        """Map a numeric heuristic score to a qualitative confidence tier."""
        if score >= self.high_threshold:
            return ConfidenceLevel.HIGH
        if score >= self.medium_threshold:
            return ConfidenceLevel.MEDIUM
        return ConfidenceLevel.LOW

    def evaluate(
        self,
        *,
        extracted_data: dict[str, object],
        field_evidence: dict[str, FieldEvidence],
        match_quality: dict[str, float],
        validation_result: ValidationResult,
        page_extractions: list[PageExtraction],
        classification_confidence: float,
    ) -> ConfidenceAssessment:
        """Calculate heuristic confidence scores for each populated field.

        Scoring weights:
        - Extraction method reliability (25%)
        - Text/label match quality (25%)
        - Pattern/Pydantic validation outcome (25%)
        - Page OCR / text source quality (15%)
        - Presence of traceable source text evidence (10%)
        """
        page_lookup = {page.page_number: page for page in page_extractions}
        scores: dict[str, float] = {}
        levels: dict[str, ConfidenceLevel] = {}

        for field_name, value in extracted_data.items():
            if value is None or (isinstance(value, str) and not value.strip()):
                continue

            evidence = field_evidence.get(field_name)
            method = evidence.extraction_method if evidence else "rule_based"

            # Human corrections receive top heuristic confidence when valid
            if method == "human_correction":
                score = 0.99 if field_name not in validation_result.invalid_fields else 0.40
                scores[field_name] = round(score, 2)
                levels[field_name] = self.score_level(scores[field_name])
                continue

            # 1. Extraction method factor
            method_score = 0.95 if method == "rule_based" else 0.80

            # 2. Match quality factor
            match_score = match_quality.get(field_name, 0.78 if method == "llm" else 0.82)

            # 3. Validation factor
            if field_name in validation_result.invalid_fields:
                validation_score = 0.25
            elif field_name in validation_result.valid_fields:
                validation_score = 0.98
            else:
                validation_score = 0.75

            # 4. OCR / source text quality factor
            page_info = page_lookup.get(evidence.page_number) if (evidence and evidence.page_number) else None
            if page_info and page_info.extraction_method == "ocr":
                if page_info.ocr_mean_confidence is not None:
                    ocr_score = max(0.35, min(1.0, page_info.ocr_mean_confidence / 100.0))
                else:
                    ocr_score = 0.70
            else:
                ocr_score = 0.97

            # 5. Supporting evidence factor
            has_evidence = bool(evidence and evidence.source_text and evidence.page_number)
            evidence_score = 0.98 if has_evidence else 0.55

            weighted = (
                0.25 * method_score
                + 0.25 * match_score
                + 0.25 * validation_score
                + 0.15 * ocr_score
                + 0.10 * evidence_score
            )
            final_score = round(max(0.0, min(0.99, weighted)), 2)

            # Cap invalid fields strictly below the manual review threshold
            if field_name in validation_result.invalid_fields:
                final_score = min(final_score, 0.45)

            scores[field_name] = final_score
            levels[field_name] = self.score_level(final_score)

        # Decide whether human review is required
        has_missing_required = len(validation_result.missing_fields) > 0
        has_validation_errors = len(validation_result.validation_errors) > 0
        has_non_high_confidence = any(score < self.high_threshold for score in scores.values())
        low_classification = classification_confidence < 0.70

        review_required = (
            has_missing_required
            or has_validation_errors
            or has_non_high_confidence
            or low_classification
            or not scores
        )
        recommended_status = (
            ProcessingStatus.NEEDS_REVIEW if review_required else ProcessingStatus.COMPLETED
        )

        return ConfidenceAssessment(
            field_confidence=scores,
            confidence_levels=levels,
            review_required=review_required,
            recommended_status=recommended_status,
        )
