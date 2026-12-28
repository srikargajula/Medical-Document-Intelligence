"""Pydantic schema for Patient Information Sheet documents."""

from __future__ import annotations

import re
from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.common import validate_iso_date


class PatientInformationSheet(BaseModel):
    """Structured representation of a synthetic Patient Information Sheet."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    patient_name: str = Field(..., min_length=2, description="Full patient name.")
    patient_id: str = Field(..., min_length=3, description="Unique patient identifier.")
    date_of_birth: date = Field(..., description="Patient date of birth (YYYY-MM-DD).")
    gender: str | None = Field(default=None, description="Patient gender.")
    phone_number: str | None = Field(default=None, description="Contact phone number.")
    address: str | None = Field(default=None, description="Mailing address.")

    @field_validator("date_of_birth", mode="before")
    @classmethod
    def check_dob(cls, value: date | str) -> date | None:
        parsed = validate_iso_date(value, "date_of_birth")
        if parsed and parsed > date.today():
            raise ValueError("date_of_birth cannot be in the future.")
        return parsed

    @field_validator("patient_id")
    @classmethod
    def check_patient_id(cls, value: str) -> str:
        if not re.match(r"^[A-Za-z0-9][A-Za-z0-9_-]{2,31}$", value):
            raise ValueError(f"patient_id '{value}' contains invalid characters or length.")
        return value

    @field_validator("phone_number")
    @classmethod
    def check_phone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        digits = re.sub(r"\D", "", value)
        if len(digits) < 7 or len(digits) > 15:
            raise ValueError(f"phone_number '{value}' must contain 7 to 15 digits.")
        return value

    @field_validator("gender")
    @classmethod
    def check_gender(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip().lower()
        mapping = {
            "m": "Male",
            "male": "Male",
            "f": "Female",
            "female": "Female",
            "non-binary": "Non-binary",
            "nonbinary": "Non-binary",
            "other": "Other",
            "prefer not to say": "Prefer not to say",
        }
        if normalized not in mapping:
            raise ValueError(f"Unrecognized gender value '{value}'.")
        return mapping[normalized]
