"""Pydantic schema for Insurance Document records."""

from __future__ import annotations

import re
from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.common import validate_iso_date


class InsuranceDocument(BaseModel):
    """Structured representation of a synthetic Insurance Document."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    insurance_provider: str = Field(..., min_length=2, description="Insurer/payer name.")
    member_id: str = Field(..., min_length=3, description="Insurance member ID.")
    policy_number: str = Field(..., min_length=3, description="Insurance policy number.")
    claim_number: str | None = Field(default=None, description="Claim tracking number.")
    patient_name: str = Field(..., min_length=2, description="Insured patient name.")
    coverage_details: str | None = Field(default=None, description="Coverage summary.")
    claim_amount: float | None = Field(default=None, ge=0.0, description="Claimed amount in USD.")
    service_date: date = Field(..., description="Date of covered service (YYYY-MM-DD).")

    @field_validator("service_date", mode="before")
    @classmethod
    def check_service_date(cls, value: date | str) -> date | None:
        return validate_iso_date(value, "service_date")

    @field_validator("member_id", "policy_number")
    @classmethod
    def check_identifier(cls, value: str) -> str:
        if not re.match(r"^[A-Za-z0-9][A-Za-z0-9_-]{2,31}$", value):
            raise ValueError(f"Identifier '{value}' contains invalid characters or length.")
        return value

    @field_validator("claim_amount", mode="before")
    @classmethod
    def check_claim_amount(cls, value: float | int | str | None) -> float | None:
        if value is None or str(value).strip() == "":
            return None
        if isinstance(value, bool):
            raise ValueError("claim_amount must be numeric, not boolean.")
        cleaned = re.sub(r"[$,\s]", "", str(value))
        try:
            amount = float(cleaned)
        except ValueError as exc:
            raise ValueError(f"claim_amount '{value}' must be a valid number.") from exc
        if amount < 0:
            raise ValueError(f"claim_amount '{amount}' cannot be negative.")
        return round(amount, 2)
