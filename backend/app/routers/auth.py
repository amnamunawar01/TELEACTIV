"""Authentication, profile management, and AI consent endpoints."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from app.core.security import (
    get_current_user,
    login_auth_user,
    refresh_auth_session,
    register_auth_user,
    require_patient,
)
from app.db.pool import db_connection
from app.schemas.models import (
    AIConsentRequest,
    DoctorRegisterRequest,
    LoginRequest,
    PatientProfileUpdate,
    PatientRegisterRequest,
    RefreshRequest,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _fetch_profile_with_counts(user_id: str) -> dict[str, Any]:
    with db_connection() as conn:
        user = conn.execute(
            """
            SELECT p.id, p.role, p.full_name, p.email, p.phone, p.age, p.sex,
                   p.preferred_language, p.ai_consent_granted, p.ai_consent_at,
                   p.chronic_conditions, p.allergies, p.created_at,
                   dp.doctor_code, dp.specialization, dp.sub_specialties,
                   dp.qualifications, dp.license_number, dp.experience_years,
                   dp.languages AS doctor_languages, dp.consultation_fee_pkr,
                   dp.bio, dp.clinic_city, dp.is_available, dp.approval_status
            FROM public.profiles p
            LEFT JOIN public.doctor_profiles dp ON dp.user_id = p.id
            WHERE p.id = %s
            """,
            (user_id,),
        ).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="Profile not found.")
        user["id"] = str(user["id"])

        counts: dict[str, int] = {}
        if user["role"] == "patient":
            counts["conversations"] = conn.execute(
                "SELECT COUNT(*) AS c FROM public.conversations WHERE patient_id = %s AND is_deleted = FALSE",
                (user_id,),
            ).fetchone()["c"]
            counts["assessments"] = conn.execute(
                "SELECT COUNT(*) AS c FROM public.assessments WHERE patient_id = %s",
                (user_id,),
            ).fetchone()["c"]
            counts["active_consultations"] = conn.execute(
                "SELECT COUNT(*) AS c FROM public.consultation_requests WHERE patient_id = %s AND status IN ('pending', 'accepted')",
                (user_id,),
            ).fetchone()["c"]
        elif user["role"] == "doctor":
            counts["pending_requests"] = conn.execute(
                "SELECT COUNT(*) AS c FROM public.consultation_requests WHERE doctor_id = %s AND status = 'pending'",
                (user_id,),
            ).fetchone()["c"]
            counts["accepted_requests"] = conn.execute(
                "SELECT COUNT(*) AS c FROM public.consultation_requests WHERE doctor_id = %s AND status = 'accepted'",
                (user_id,),
            ).fetchone()["c"]
            counts["completed_requests"] = conn.execute(
                "SELECT COUNT(*) AS c FROM public.consultation_requests WHERE doctor_id = %s AND status = 'completed'",
                (user_id,),
            ).fetchone()["c"]
            counts["unique_patients"] = conn.execute(
                "SELECT COUNT(DISTINCT patient_id) AS c FROM public.consultation_requests WHERE doctor_id = %s",
                (user_id,),
            ).fetchone()["c"]
        elif user["role"] == "admin":
            counts["pending_doctors"] = conn.execute(
                "SELECT COUNT(*) AS c FROM public.doctor_profiles WHERE approval_status = 'pending'",
                (),
            ).fetchone()["c"]
            counts["approved_doctors"] = conn.execute(
                "SELECT COUNT(*) AS c FROM public.doctor_profiles WHERE approval_status = 'approved'",
                (),
            ).fetchone()["c"]

        counts["unread_notifications"] = conn.execute(
            "SELECT COUNT(*) AS c FROM public.notifications WHERE user_id = %s AND is_read = FALSE",
            (user_id,),
        ).fetchone()["c"]

        user["counts"] = counts
        return user


@router.post("/register/patient", status_code=201)
def register_patient(payload: PatientRegisterRequest):
    uid, tokens = register_auth_user(payload.email, payload.password, payload.full_name.strip(), "patient")
    with db_connection() as conn:
        conn.execute(
            """
            INSERT INTO public.profiles (id, role, full_name, email, phone, age, sex, preferred_language)
            VALUES (%s, 'patient', %s, %s, %s, %s, %s, %s)
            ON CONFLICT (id) DO NOTHING
            """,
            (
                uid,
                payload.full_name.strip(),
                payload.email.strip().lower(),
                payload.phone,
                payload.age,
                payload.sex,
                payload.preferred_language,
            ),
        )
    return {
        "message": "Patient account created successfully.",
        **tokens,
        "user": _fetch_profile_with_counts(uid),
    }


@router.post("/register/doctor", status_code=201)
def register_doctor(payload: DoctorRegisterRequest):
    uid, tokens = register_auth_user(payload.email, payload.password, payload.full_name.strip(), "doctor")
    with db_connection() as conn:
        conn.execute(
            """
            INSERT INTO public.profiles (id, role, full_name, email, phone, preferred_language)
            VALUES (%s, 'doctor', %s, %s, %s, 'en')
            ON CONFLICT (id) DO NOTHING
            """,
            (uid, payload.full_name.strip(), payload.email.strip().lower(), payload.phone),
        )
        conn.execute(
            """
            INSERT INTO public.doctor_profiles (
                user_id, specialization, qualifications, license_number,
                experience_years, languages, consultation_fee_pkr, clinic_city, bio,
                is_available, approval_status
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE, 'pending')
            """,
            (
                uid,
                payload.specialization.strip(),
                payload.qualifications.strip(),
                payload.license_number.strip(),
                payload.experience_years,
                payload.languages or ["English", "Urdu"],
                payload.consultation_fee_pkr,
                payload.clinic_city.strip(),
                payload.bio.strip(),
            ),
        )
    return {
        "message": "Doctor account created. Your profile is pending administrator approval before appearing to patients.",
        **tokens,
        "user": _fetch_profile_with_counts(uid),
    }


@router.post("/login")
def login(payload: LoginRequest):
    uid, tokens = login_auth_user(payload.email, payload.password)
    return {
        "message": "Signed in successfully.",
        **tokens,
        "user": _fetch_profile_with_counts(uid),
    }


@router.post("/refresh")
def refresh(payload: RefreshRequest):
    tokens = refresh_auth_session(payload.refresh_token)
    return tokens


@router.get("/me")
def me(user: dict[str, Any] = Depends(get_current_user)):
    return {"user": _fetch_profile_with_counts(user["id"])}


@router.patch("/profile")
def update_patient_profile(
    payload: PatientProfileUpdate,
    user: dict[str, Any] = Depends(require_patient),
):
    updates: list[str] = []
    params: list[Any] = []
    for field in ("full_name", "phone", "age", "sex", "preferred_language", "chronic_conditions", "allergies"):
        value = getattr(payload, field)
        if value is not None:
            updates.append(f"{field} = %s")
            params.append(value.strip() if isinstance(value, str) else value)
    if not updates:
        return {"user": _fetch_profile_with_counts(user["id"])}
    params.append(user["id"])
    with db_connection(user_id=user["id"]) as conn:
        conn.execute(f"UPDATE public.profiles SET {', '.join(updates)} WHERE id = %s", tuple(params))
    return {"message": "Profile updated.", "user": _fetch_profile_with_counts(user["id"])}


@router.post("/consent")
def update_ai_consent(
    payload: AIConsentRequest,
    user: dict[str, Any] = Depends(require_patient),
):
    now = datetime.now(timezone.utc) if payload.granted else None
    with db_connection(user_id=user["id"]) as conn:
        conn.execute(
            "UPDATE public.profiles SET ai_consent_granted = %s, ai_consent_at = %s WHERE id = %s",
            (payload.granted, now, user["id"]),
        )
    return {
        "message": "AI privacy consent updated.",
        "ai_consent_granted": payload.granted,
        "user": _fetch_profile_with_counts(user["id"]),
    }
