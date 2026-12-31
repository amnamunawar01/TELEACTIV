"""Doctor directory, transparent recommendation ranking, and doctor profile management."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.security import get_current_user, require_doctor, require_patient
from app.db.pool import db_connection
from app.schemas.models import DoctorAvailabilityUpdate, DoctorProfileUpdate
from app.services.doctor_matcher import infer_specialty, rank_doctors

router = APIRouter(prefix="/api/doctors", tags=["doctors"])

_DOCTOR_SELECT = """
    SELECT dp.user_id, dp.doctor_code, p.full_name, p.email,
           dp.specialization, dp.sub_specialties, dp.qualifications,
           dp.license_number, dp.experience_years, dp.languages,
           dp.consultation_fee_pkr, dp.bio, dp.clinic_city,
           dp.is_available, dp.approval_status
    FROM public.doctor_profiles dp
    JOIN public.profiles p ON p.id = dp.user_id
"""


def _serialize_doctor(row: dict[str, Any]) -> dict[str, Any]:
    d = dict(row)
    d["user_id"] = str(d["user_id"])
    return d


@router.get("")
def list_approved_doctors(
    specialization: str | None = Query(default=None),
    max_fee: int | None = Query(default=None, ge=0),
    language: str | None = Query(default=None),
    available_only: bool = Query(default=False),
    q: str = Query(default=""),
    user: dict[str, Any] = Depends(get_current_user),
):
    conditions = ["dp.approval_status = 'approved'"]
    params: list[Any] = []

    if specialization:
        conditions.append("dp.specialization ILIKE %s")
        params.append(f"%{specialization.strip()}%")
    if max_fee is not None:
        conditions.append("dp.consultation_fee_pkr <= %s")
        params.append(max_fee)
    if language:
        conditions.append("%s = ANY(dp.languages)")
        params.append(language.strip())
    if available_only:
        conditions.append("dp.is_available = TRUE")
    if q.strip():
        like = f"%{q.strip()}%"
        conditions.append("(p.full_name ILIKE %s OR dp.specialization ILIKE %s OR dp.bio ILIKE %s)")
        params.extend([like, like, like])

    sql = f"{_DOCTOR_SELECT} WHERE {' AND '.join(conditions)} ORDER BY dp.is_available DESC, dp.experience_years DESC"
    with db_connection(user_id=user["id"]) as conn:
        rows = conn.execute(sql, tuple(params)).fetchall()
        specs = conn.execute(
            "SELECT DISTINCT specialization FROM public.doctor_profiles WHERE approval_status = 'approved' ORDER BY specialization"
        ).fetchall()
    return {
        "doctors": [_serialize_doctor(r) for r in rows],
        "specializations": [s["specialization"] for s in specs],
    }


@router.get("/recommend")
def recommend_doctors(
    conversation_id: str | None = Query(default=None),
    assessment_id: str | None = Query(default=None),
    specialty: str | None = Query(default=None),
    max_fee: int | None = Query(default=None, ge=0),
    user: dict[str, Any] = Depends(require_patient),
):
    """Recommend Best Match + alternative approved doctors with transparent match reasons."""
    symptoms: list[str] = []
    urgency: str | None = None
    recommended_spec = specialty
    lang = user.get("preferred_language") or "en"
    free_text = ""
    age = user.get("age")
    pregnant = None

    with db_connection(user_id=user["id"]) as conn:
        if conversation_id:
            conv = conn.execute(
                """
                SELECT title, urgency, recommended_specialty, symptom_state, language
                FROM public.conversations
                WHERE id = %s AND patient_id = %s
                """,
                (conversation_id, user["id"]),
            ).fetchone()
            if conv:
                state = conv.get("symptom_state") or {}
                symptoms = list(state.get("symptoms") or [])
                urgency = conv.get("urgency")
                recommended_spec = recommended_spec or conv.get("recommended_specialty")
                lang = conv.get("language") or lang
                free_text = conv.get("title") or ""
                age = state.get("age", age)
                pregnant = state.get("pregnant")
        elif assessment_id:
            assess = conn.execute(
                """
                SELECT title, urgency, recommended_specialty, symptom_state
                FROM public.assessments
                WHERE id = %s AND patient_id = %s
                """,
                (assessment_id, user["id"]),
            ).fetchone()
            if assess:
                state = assess.get("symptom_state") or {}
                symptoms = list(state.get("symptoms") or [])
                urgency = assess.get("urgency")
                recommended_spec = recommended_spec or assess.get("recommended_specialty")
                free_text = assess.get("title") or ""
                age = state.get("age", age)
                pregnant = state.get("pregnant")

        inferred_primary, secondary = infer_specialty(symptoms, free_text, age=age, pregnant=pregnant)
        primary_spec = recommended_spec or inferred_primary

        conds = ["dp.approval_status = 'approved'"]
        params: list[Any] = []
        if max_fee is not None:
            conds.append("dp.consultation_fee_pkr <= %s")
            params.append(max_fee)

        docs = conn.execute(f"{_DOCTOR_SELECT} WHERE {' AND '.join(conds)}", tuple(params)).fetchall()

    ranked = rank_doctors(
        docs,
        primary_specialty=primary_spec,
        secondary_specialties=secondary,
        patient_language=lang,
        symptoms=symptoms,
    )
    return {
        "urgency": urgency,
        "is_emergency": urgency == "Emergency",
        "emergency_advice": (
            "Emergency detected: Please call 1122 (or your local emergency service) or go to the nearest Emergency Room immediately before scheduling an online consultation."
            if urgency == "Emergency"
            else None
        ),
        "recommended_specialty": primary_spec,
        "best_match": ranked[0] if ranked else None,
        "alternatives": ranked[1:] if len(ranked) > 1 else [],
        "doctors": ranked,
    }


@router.get("/{doctor_id}")
def get_doctor_profile(
    doctor_id: str,
    user: dict[str, Any] = Depends(get_current_user),
):
    with db_connection(user_id=user["id"]) as conn:
        row = conn.execute(
            f"{_DOCTOR_SELECT} WHERE dp.user_id = %s AND (dp.approval_status = 'approved' OR dp.user_id = %s)",
            (doctor_id, user["id"]),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Doctor profile not found.")
    return {"doctor": _serialize_doctor(row)}


@router.patch("/me/profile")
def update_my_doctor_profile(
    payload: DoctorProfileUpdate,
    user: dict[str, Any] = Depends(require_doctor),
):
    with db_connection(user_id=user["id"]) as conn:
        if payload.full_name is not None:
            conn.execute(
                "UPDATE public.profiles SET full_name = %s WHERE id = %s",
                (payload.full_name.strip(), user["id"]),
            )
        doc_fields = (
            "specialization",
            "sub_specialties",
            "qualifications",
            "experience_years",
            "languages",
            "consultation_fee_pkr",
            "clinic_city",
            "bio",
            "is_available",
        )
        updates: list[str] = []
        params: list[Any] = []
        for f in doc_fields:
            val = getattr(payload, f)
            if val is not None:
                updates.append(f"{f} = %s")
                params.append(val.strip() if isinstance(val, str) else val)
        if updates:
            params.append(user["id"])
            conn.execute(
                f"UPDATE public.doctor_profiles SET {', '.join(updates)} WHERE user_id = %s",
                tuple(params),
            )
        row = conn.execute(f"{_DOCTOR_SELECT} WHERE dp.user_id = %s", (user["id"],)).fetchone()
    return {"message": "Doctor profile updated.", "doctor": _serialize_doctor(row)}


@router.patch("/me/availability")
def toggle_availability(
    payload: DoctorAvailabilityUpdate,
    user: dict[str, Any] = Depends(require_doctor),
):
    with db_connection(user_id=user["id"]) as conn:
        conn.execute(
            "UPDATE public.doctor_profiles SET is_available = %s WHERE user_id = %s",
            (payload.is_available, user["id"]),
        )
    return {
        "message": "Availability updated.",
        "is_available": payload.is_available,
    }
