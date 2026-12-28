"""Pydantic schema validation and missing-field detection service."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, ValidationError

from app.models.common import DocumentType, ValidationErrorDetail, ValidationStatus
from app.models.encounter import MedicalEncounterReport
from app.models.insurance import InsuranceDocument
from app.models.laboratory import LaboratoryReport
from app.models.patient import PatientInformationSheet
from app.services.extraction_service import DOCUMENT_FIELDS

SCHEMA_REGISTRY: dict[DocumentType, type[BaseModel]] = {
    DocumentType.PATIENT_INFORMATION: PatientInformationSheet,
    DocumentType.MEDICAL_ENCOUNTER: MedicalEncounterReport,
    DocumentType.LABORATORY_REPORT: LaboratoryReport,
    DocumentType.INSURANCE_DOCUMENT: InsuranceDocument,
}


@dataclass
class ValidationResult:
    """Comprehensive document and field-level validation outcome."""

    validation_status: ValidationStatus
    validated_data: dict[str, Any] = field(default_factory=dict)
    missing_fields: list[str] = field(default_factory=list)
    missing_optional_fields: list[str] = field(default_factory=list)
    validation_errors: list[ValidationErrorDetail] = field(default_factory=list)
    valid_fields: set[str] = field(default_factory=set)
    invalid_fields: set[str] = field(default_factory=set)


class ValidationService:
    """Validates extracted data against the document category's Pydantic model."""

    def validate(
        self,
        *,
        document_type: DocumentType,
        extracted_data: dict[str, Any],
        normalization_issues: dict[str, str] | None = None,
    ) -> ValidationResult:
        """Validate ``extracted_data`` and explicitly report missing and invalid fields."""
        model_cls = SCHEMA_REGISTRY.get(document_type)
        if model_cls is None:
            return ValidationResult(
                validation_status=ValidationStatus.UNKNOWN,
                validated_data=dict(extracted_data),
                validation_errors=[
                    ValidationErrorDetail(
                        field="document_type",
                        error_type="unrecognized_value",
                        message="Document type could not be classified into a supported schema.",
                        raw_value=document_type.value,
                        severity="error",
                    )
                ],
            )

        schema_fields = DOCUMENT_FIELDS[document_type]
        required_fields = [
            name for name, info in model_cls.model_fields.items() if info.is_required()
        ]
        optional_fields = [
            name for name, info in model_cls.model_fields.items() if not info.is_required()
        ]

        normalized_input = {field_name: extracted_data.get(field_name) for field_name in schema_fields}
        missing_required: list[str] = []
        missing_optional: list[str] = []
        errors: list[ValidationErrorDetail] = []
        invalid_fields: set[str] = set()

        for fname in required_fields:
            val = normalized_input.get(fname)
            if val is None or (isinstance(val, str) and not val.strip()):
                missing_required.append(fname)
                errors.append(
                    ValidationErrorDetail(
                        field=fname,
                        error_type="missing_required",
                        message=f"Required field '{fname}' is missing from the document.",
                        raw_value=None,
                        severity="error",
                    )
                )

        for fname in optional_fields:
            val = normalized_input.get(fname)
            if val is None or (isinstance(val, str) and not val.strip()):
                missing_optional.append(fname)

        # Include explicit normalization failures before Pydantic validation
        norm_map = normalization_issues or {}
        validated_output = dict(normalized_input)

        try:
            model_instance = model_cls.model_validate(normalized_input)
            dumped = model_instance.model_dump(mode="json")
            validated_output.update(dumped)
        except ValidationError as exc:
            # Map each Pydantic error to a structured ValidationErrorDetail
            seen_missing = set(missing_required)
            for err in exc.errors():
                loc = err.get("loc", ())
                fname = str(loc[0]) if loc else "document"
                msg = err.get("msg", "Invalid field value.")
                raw_val = normalized_input.get(fname)

                if fname in seen_missing and (raw_val is None or str(raw_val).strip() == ""):
                    continue

                error_type = self._classify_error_type(fname, msg, err.get("type", ""))
                detail_msg = norm_map.get(fname) or msg
                errors.append(
                    ValidationErrorDetail(
                        field=fname,
                        error_type=error_type,
                        message=detail_msg,
                        raw_value=raw_val,
                        severity="error",
                    )
                )
                invalid_fields.add(fname)

            # Still try validating each individual populated field to identify valid fields accurately
            for fname in schema_fields:
                if fname in missing_required or fname in invalid_fields or fname in missing_optional:
                    continue
                # If a field passed without appearing in exc.errors(), mark it valid
                # (we check via set membership below)

        # Determine valid fields cleanly
        valid_fields = {
            fname
            for fname in schema_fields
            if fname not in missing_required
            and fname not in missing_optional
            and fname not in invalid_fields
            and normalized_input.get(fname) is not None
        }

        if not errors:
            status = ValidationStatus.VALID
        elif missing_required and not invalid_fields:
            status = ValidationStatus.PARTIAL
        else:
            status = ValidationStatus.INVALID

        return ValidationResult(
            validation_status=status,
            validated_data=validated_output,
            missing_fields=missing_required,
            missing_optional_fields=missing_optional,
            validation_errors=errors,
            valid_fields=valid_fields,
            invalid_fields=invalid_fields,
        )

    @staticmethod
    def _classify_error_type(field_name: str, message: str, pydantic_type: str) -> str:
        msg_lower = message.lower()
        if pydantic_type == "missing" or "missing" in msg_lower:
            return "missing_required"
        if "date" in field_name or "date" in msg_lower:
            return "invalid_date"
        if field_name in {"test_result", "claim_amount"} or "number" in msg_lower or "numeric" in msg_lower:
            return "invalid_number"
        if "unrecognized" in msg_lower:
            return "unrecognized_value"
        return "invalid_format"
