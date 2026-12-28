"""Pydantic schema for Medical Encounter Report documents."""

from __future__ import annotations

import re
from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.common import validate_iso_date


class MedicalEncounterReport(BaseModel):
    """Structured representation of a synthetic Medical Encounter Report."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    patient_name: str = Field(..., min_length=2, description="Full patient name.")
    encounter_id: str = Field(..., min_length=3, description="Unique encounter identifier.")
    provider_name: str = Field(..., min_length=2, description="Attending provider name.")
    encounter_date: date = Field(..., description="Date of clinical encounter (YYYY-MM-DD).")
    chief_complaint: str | None = Field(default=None, description="Primary reason for visit.")
    diagnosis: str = Field(..., min_length=2, description="Documented diagnosis.")
    treatment_plan: str | None = Field(default=None, description="Prescribed treatment plan.")
    clinical_notes: str | None = Field(default=None, description="Additional clinical notes.")

    @field_validator("encounter_date", mode="before")
    @classmethod
    def check_encounter_date(cls, value: date | str) -> date | None:
        return validate_iso_date(value, "encounter_date")

    @field_validator("encounter_id")
    @classmethod
    def check_encounter_id(cls, value: str) -> str:
        if not re.match(r"^[A-Za-z0-9][A-Za-z0-9_-]{2,31}$", value):
            raise ValueError(f"encounter_id '{value}' contains invalid characters or length.")
        return value
