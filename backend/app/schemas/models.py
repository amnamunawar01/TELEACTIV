"""Pydantic v2 request and response schemas for TeleACTIV API."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, EmailStr, Field

UrgencyLevel = Literal["Emergency", "Urgent", "See a Doctor Soon", "Self-Care"]
LanguageCode = Literal["en", "ur", "roman_ur"]


class PatientRegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    phone: str | None = Field(default=None, max_length=30)
    age: int | None = Field(default=None, ge=0, le=120)
    sex: Literal["female", "male", "other", "prefer_not_to_say"] | None = None
    preferred_language: LanguageCode = "en"


class DoctorRegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    phone: str | None = Field(default=None, max_length=30)
    specialization: str = Field(min_length=2, max_length=100)
    qualifications: str = Field(min_length=2, max_length=200)
    license_number: str = Field(min_length=3, max_length=80)
    experience_years: int = Field(default=0, ge=0, le=70)
    languages: list[str] = Field(default_factory=lambda: ["English", "Urdu"])
    consultation_fee_pkr: int = Field(default=1500, ge=0, le=100000)
    clinic_city: str = Field(default="Islamabad", max_length=80)
    bio: str = Field(default="", max_length=1000)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=10)


class PatientProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=100)
    phone: str | None = Field(default=None, max_length=30)
    age: int | None = Field(default=None, ge=0, le=120)
    sex: Literal["female", "male", "other", "prefer_not_to_say"] | None = None
    preferred_language: LanguageCode | None = None
    chronic_conditions: list[str] | None = None
    allergies: list[str] | None = None


class AIConsentRequest(BaseModel):
    granted: bool


class DoctorProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=100)
    specialization: str | None = Field(default=None, min_length=2, max_length=100)
    sub_specialties: list[str] | None = None
    qualifications: str | None = Field(default=None, min_length=2, max_length=200)
    experience_years: int | None = Field(default=None, ge=0, le=70)
    languages: list[str] | None = None
    consultation_fee_pkr: int | None = Field(default=None, ge=0, le=100000)
    clinic_city: str | None = Field(default=None, max_length=80)
    bio: str | None = Field(default=None, max_length=1000)
    is_available: bool | None = None


class DoctorAvailabilityUpdate(BaseModel):
    is_available: bool


class ConversationCreateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    language: LanguageCode | None = None


class ConversationRenameRequest(BaseModel):
    title: str = Field(min_length=1, max_length=120)


class SendMessageRequest(BaseModel):
    content: str = Field(min_length=1, max_length=4000)
    use_external_ai: bool = True


class ConsultationCreateRequest(BaseModel):
    doctor_id: str
    conversation_id: str | None = None
    assessment_id: str | None = None
    patient_consent_shared: bool = Field(
        description="Patient must explicitly consent to share their triage summary with the selected doctor."
    )
    patient_notes: str = Field(default="", max_length=1500)


class ConsultationActionRequest(BaseModel):
    doctor_notes: str = Field(default="", max_length=2000)


class DoctorApprovalRequest(BaseModel):
    status: Literal["approved", "rejected"]
