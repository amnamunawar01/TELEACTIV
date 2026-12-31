"""Consultation requests, doctor triage queue, status transitions, and live notifications."""
from __future__ import annotations

import json
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from psycopg.errors import RaiseException, UniqueViolation

from app.core.events import broker
from app.core.security import get_current_user, require_approved_doctor, require_patient
from app.db.pool import db_connection
from app.schemas.models import ConsultationActionRequest, ConsultationCreateRequest

router = APIRouter(prefix="/api/consultations", tags=["consultations"])


def _serialize_request(row: dict[str, Any]) -> dict[str, Any]:
    out = dict(row)
    for k in ("id", "patient_id", "doctor_id", "conversation_id", "assessment_id"):
        if out.get(k) is not None:
            out[k] = str(out[k])
    return out


def _notify(conn, user_id: str, ntype: str, title: str, body: str, payload: dict[str, Any]) -> None:
    row = conn.execute(
        """
        INSERT INTO public.notifications (user_id, type, title, body, payload)
        VALUES (%s, %s, %s, %s, %s::jsonb)
        RETURNING id, user_id, type, title, body, payload, is_read, created_at
        """,
        (user_id, ntype, title, body, json.dumps(payload)),
    ).fetchone()
    row["id"] = str(row["id"])
    row["user_id"] = str(row["user_id"])
    broker.publish(user_id, "notification", row)
    broker.publish(user_id, "consultation_update", payload)


@router.post("", status_code=201)
def create_consultation_request(
    payload: ConsultationCreateRequest,
    user: dict[str, Any] = Depends(require_patient),
):
    if not payload.patient_consent_shared:
        raise HTTPException(
            status_code=400,
            detail="You must consent to share your triage summary before sending a consultation request.",
        )

    with db_connection() as conn:
        # Verify doctor is approved
        doc = conn.execute(
            """
            SELECT dp.user_id, dp.approval_status, dp.specialization, p.full_name
            FROM public.doctor_profiles dp
            JOIN public.profiles p ON p.id = dp.user_id
            WHERE dp.user_id = %s
            """,
            (payload.doctor_id,),
        ).fetchone()
        if not doc or doc["approval_status"] != "approved":
            raise HTTPException(status_code=404, detail="Selected doctor is not available or not yet approved.")

        # Build frozen triage snapshot from assessment or conversation
        assessment = None
        if payload.assessment_id:
            assessment = conn.execute(
                "SELECT * FROM public.assessments WHERE id = %s AND patient_id = %s",
                (payload.assessment_id, user["id"]),
            ).fetchone()
        elif payload.conversation_id:
            assessment = conn.execute(
                "SELECT * FROM public.assessments WHERE conversation_id = %s AND patient_id = %s",
                (payload.conversation_id, user["id"]),
            ).fetchone()

        conv = None
        if payload.conversation_id:
            conv = conn.execute(
                "SELECT * FROM public.conversations WHERE id = %s AND patient_id = %s",
                (payload.conversation_id, user["id"]),
            ).fetchone()
        elif assessment and assessment.get("conversation_id"):
            conv = conn.execute(
                "SELECT * FROM public.conversations WHERE id = %s AND patient_id = %s",
                (str(assessment["conversation_id"]), user["id"]),
            ).fetchone()

        if assessment:
            urgency = assessment["urgency"]
            snapshot = {
                "title": assessment["title"],
                "urgency": assessment["urgency"],
                "symptoms_summary": assessment["symptoms_summary"],
                "symptom_state": assessment["symptom_state"],
                "emergency_flags": assessment["emergency_flags"],
                "reason": assessment["reason"],
                "next_steps": assessment["next_steps"],
                "warning_signs": assessment["warning_signs"],
                "recommended_specialty": assessment["recommended_specialty"],
            }
            assessment_id = str(assessment["id"])
            conversation_id = str(assessment["conversation_id"]) if assessment.get("conversation_id") else payload.conversation_id
        elif conv:
            urgency = conv.get("urgency") or "See a Doctor Soon"
            t_sum = conv.get("triage_summary") or {}
            state = conv.get("symptom_state") or {}
            snapshot = {
                "title": conv["title"],
                "urgency": urgency,
                "symptoms_summary": ", ".join(state.get("symptoms") or []) or conv["title"],
                "symptom_state": state,
                "emergency_flags": conv.get("emergency_flags") or [],
                "reason": t_sum.get("reason") or "Patient requested medical review.",
                "next_steps": t_sum.get("next_steps") or [],
                "warning_signs": t_sum.get("warning_signs") or [],
                "recommended_specialty": conv.get("recommended_specialty") or doc["specialization"],
            }
            assessment_id = None
            conversation_id = str(conv["id"])
        else:
            urgency = "See a Doctor Soon"
            snapshot = {
                "title": "Direct consultation request",
                "urgency": urgency,
                "symptoms_summary": payload.patient_notes.strip() or "Patient requested a consultation.",
                "symptom_state": {"age": user.get("age"), "existing_conditions": user.get("chronic_conditions") or []},
                "emergency_flags": [],
                "reason": "Direct patient consultation request.",
                "next_steps": [],
                "warning_signs": [],
                "recommended_specialty": doc["specialization"],
            }
            assessment_id = None
            conversation_id = None

        req_id = str(uuid.uuid4())
        try:
            row = conn.execute(
                """
                INSERT INTO public.consultation_requests (
                    id, patient_id, doctor_id, conversation_id, assessment_id,
                    urgency, status, patient_consent_shared, patient_notes, triage_snapshot
                )
                VALUES (%s, %s, %s, %s, %s, %s, 'pending', TRUE, %s, %s::jsonb)
                RETURNING *
                """,
                (
                    req_id,
                    user["id"],
                    payload.doctor_id,
                    conversation_id,
                    assessment_id,
                    urgency,
                    payload.patient_notes.strip(),
                    json.dumps(snapshot),
                ),
            ).fetchone()
        except UniqueViolation:
            raise HTTPException(
                status_code=409,
                detail="You already have a pending consultation request with this doctor. Wait for a response or cancel the existing request first.",
            )
        except RaiseException as exc:
            raise HTTPException(status_code=400, detail=str(exc))

        _notify(
            conn,
            payload.doctor_id,
            "consultation_requested",
            f"New {urgency} consultation request",
            f"{user['full_name']} sent a {urgency} triage summary ({snapshot['title']}).",
            {"request_id": req_id, "status": "pending", "urgency": urgency},
        )

    return {
        "message": f"Consultation request sent to {doc['full_name']}.",
        "consultation": _serialize_request(row),
    }


@router.get("")
def list_consultations(user: dict[str, Any] = Depends(get_current_user)):
    """Return role-scoped consultation requests (doctors get urgency-sorted queue of ONLY their patients)."""
    with db_connection(user_id=user["id"]) as conn:
        if user["role"] == "patient":
            rows = conn.execute(
                """
                SELECT cr.*,
                       dp.doctor_code, dp.specialization, dp.qualifications, dp.consultation_fee_pkr,
                       doc_p.full_name AS doctor_name
                FROM public.consultation_requests cr
                JOIN public.doctor_profiles dp ON dp.user_id = cr.doctor_id
                JOIN public.profiles doc_p ON doc_p.id = cr.doctor_id
                WHERE cr.patient_id = %s
                ORDER BY cr.created_at DESC
                """,
                (user["id"],),
            ).fetchall()
            return {"consultations": [_serialize_request(r) for r in rows]}

        if user["role"] == "doctor":
            rows = conn.execute(
                """
                SELECT cr.*,
                       pat_p.full_name AS patient_name, pat_p.email AS patient_email,
                       pat_p.age AS patient_age, pat_p.sex AS patient_sex,
                       pat_p.preferred_language AS patient_language
                FROM public.consultation_requests cr
                JOIN public.profiles pat_p ON pat_p.id = cr.patient_id
                WHERE cr.doctor_id = %s
                ORDER BY
                    CASE cr.status WHEN 'pending' THEN 1 WHEN 'accepted' THEN 2 ELSE 3 END ASC,
                    cr.urgency_rank ASC,
                    cr.created_at ASC
                """,
                (user["id"],),
            ).fetchall()
            serialized = [_serialize_request(r) for r in rows]

            # Build deduplicated patients list (ONLY patients who requested this doctor)
            patients_map: dict[str, dict[str, Any]] = {}
            for item in serialized:
                pid = item["patient_id"]
                if pid not in patients_map:
                    patients_map[pid] = {
                        "patient_id": pid,
                        "patient_name": item["patient_name"],
                        "patient_age": item.get("patient_age"),
                        "patient_sex": item.get("patient_sex"),
                        "latest_urgency": item["urgency"],
                        "latest_status": item["status"],
                        "latest_request_id": item["id"],
                        "latest_title": (item.get("triage_snapshot") or {}).get("title", "Triage summary"),
                        "last_requested_at": item["created_at"],
                        "request_count": 0,
                    }
                patients_map[pid]["request_count"] += 1

            return {
                "consultations": serialized,
                "patients": list(patients_map.values()),
            }

        raise HTTPException(status_code=403, detail="Role cannot access consultations.")


@router.get("/{request_id}")
def get_consultation_detail(
    request_id: str,
    user: dict[str, Any] = Depends(get_current_user),
):
    with db_connection(user_id=user["id"]) as conn:
        row = conn.execute(
            """
            SELECT cr.*,
                   pat_p.full_name AS patient_name, pat_p.age AS patient_age, pat_p.sex AS patient_sex,
                   pat_p.chronic_conditions AS patient_conditions, pat_p.allergies AS patient_allergies,
                   doc_p.full_name AS doctor_name, dp.specialization, dp.doctor_code, dp.consultation_fee_pkr
            FROM public.consultation_requests cr
            JOIN public.profiles pat_p ON pat_p.id = cr.patient_id
            JOIN public.profiles doc_p ON doc_p.id = cr.doctor_id
            JOIN public.doctor_profiles dp ON dp.user_id = cr.doctor_id
            WHERE cr.id = %s AND (cr.patient_id = %s OR cr.doctor_id = %s)
            """,
            (request_id, user["id"], user["id"]),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Consultation request not found.")
    return {"consultation": _serialize_request(row)}


@router.post("/{request_id}/cancel")
def cancel_consultation(
    request_id: str,
    user: dict[str, Any] = Depends(require_patient),
):
    with db_connection() as conn:
        row = conn.execute(
            "SELECT * FROM public.consultation_requests WHERE id = %s AND patient_id = %s",
            (request_id, user["id"]),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Consultation request not found.")
        if row["status"] != "pending":
            raise HTTPException(status_code=400, detail="Only pending consultation requests can be cancelled.")

        updated = conn.execute(
            "UPDATE public.consultation_requests SET status = 'cancelled' WHERE id = %s RETURNING *",
            (request_id,),
        ).fetchone()
        _notify(
            conn,
            str(row["doctor_id"]),
            "consultation_cancelled",
            "Consultation request cancelled",
            f"{user['full_name']} cancelled their pending consultation request.",
            {"request_id": request_id, "status": "cancelled"},
        )
    return {"message": "Consultation request cancelled.", "consultation": _serialize_request(updated)}


def _doctor_transition(
    request_id: str,
    target_status: str,
    notes: str,
    doctor: dict[str, Any],
) -> dict[str, Any]:
    with db_connection() as conn:
        row = conn.execute(
            "SELECT * FROM public.consultation_requests WHERE id = %s AND doctor_id = %s",
            (request_id, doctor["id"]),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Consultation request not found.")

        try:
            updated = conn.execute(
                """
                UPDATE public.consultation_requests
                SET status = %s,
                    doctor_notes = CASE WHEN %s <> '' THEN %s ELSE doctor_notes END
                WHERE id = %s AND doctor_id = %s
                RETURNING *
                """,
                (target_status, notes.strip(), notes.strip(), request_id, doctor["id"]),
            ).fetchone()
        except RaiseException:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot move consultation from '{row['status']}' to '{target_status}'.",
            )

        title_map = {
            "accepted": "Consultation request accepted",
            "declined": "Consultation request declined",
            "completed": "Consultation marked completed",
        }
        body_map = {
            "accepted": f"{doctor['full_name']} accepted your consultation request. Audio calling is coming soon in Module 2.",
            "declined": f"{doctor['full_name']} declined your consultation request. You can select another available doctor.",
            "completed": f"{doctor['full_name']} marked your consultation as completed.",
        }
        _notify(
            conn,
            str(row["patient_id"]),
            f"consultation_{target_status}",
            title_map[target_status],
            body_map[target_status],
            {"request_id": request_id, "status": target_status, "doctor_name": doctor["full_name"]},
        )

    return {"message": title_map[target_status] + ".", "consultation": _serialize_request(updated)}


@router.post("/{request_id}/accept")
def accept_consultation(
    request_id: str,
    payload: ConsultationActionRequest | None = None,
    doctor: dict[str, Any] = Depends(require_approved_doctor),
):
    return _doctor_transition(request_id, "accepted", payload.doctor_notes if payload else "", doctor)


@router.post("/{request_id}/decline")
def decline_consultation(
    request_id: str,
    payload: ConsultationActionRequest | None = None,
    doctor: dict[str, Any] = Depends(require_approved_doctor),
):
    return _doctor_transition(request_id, "declined", payload.doctor_notes if payload else "", doctor)


@router.post("/{request_id}/complete")
def complete_consultation(
    request_id: str,
    payload: ConsultationActionRequest | None = None,
    doctor: dict[str, Any] = Depends(require_approved_doctor),
):
    return _doctor_transition(request_id, "completed", payload.doctor_notes if payload else "", doctor)
