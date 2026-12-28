"""Pydantic schema for Laboratory Report documents."""

from __future__ import annotations

import re
from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.common import validate_iso_date


class LaboratoryReport(BaseModel):
    """Structured representation of a synthetic Laboratory Report."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    patient_name: str = Field(..., min_length=2, description="Full patient name.")
    lab_id: str = Field(..., min_length=3, description="Unique laboratory order/report ID.")
    test_name: str = Field(..., min_length=2, description="Diagnostic test name.")
    test_result: float = Field(..., description="Numeric laboratory test result.")
    reference_range: str | None = Field(default=None, description="Normal reference range.")
    unit: str | None = Field(default=None, description="Measurement unit (e.g., g/dL, mg/dL).")
    test_date: date = Field(..., description="Date test was performed (YYYY-MM-DD).")

    @field_validator("test_date", mode="before")
    @classmethod
    def check_test_date(cls, value: date | str) -> date | None:
        return validate_iso_date(value, "test_date")

    @field_validator("lab_id")
    @classmethod
    def check_lab_id(cls, value: str) -> str:
        if not re.match(r"^[A-Za-z0-9][A-Za-z0-9_-]{2,31}$", value):
            raise ValueError(f"lab_id '{value}' contains invalid characters or length.")
        return value

    @field_validator("test_result", mode="before")
    @classmethod
    def check_test_result(cls, value: float | int | str) -> float:
        if isinstance(value, bool):
            raise ValueError("test_result must be numeric, not boolean.")
        try:
            numeric = float(str(value).replace(",", "").strip())
        except ValueError as exc:
            raise ValueError(f"test_result '{value}' must be a valid number.") from exc
        if numeric < 0:
            raise ValueError(f"test_result '{numeric}' cannot be negative.")
        return numeric
