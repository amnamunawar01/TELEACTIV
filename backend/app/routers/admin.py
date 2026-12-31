"""Admin endpoints for doctor account verification & approval."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from app.core.events import broker
from app.core.security import require_admin
from app.db.pool import db_connection
from app.schemas.models import DoctorApprovalRequest

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/doctors")
def list_all_doctors_for_admin(admin: dict[str, Any] = Depends(require_admin)):
    with db_connection(user_id=admin["id"]) as conn:
        rows = conn.execute(
            """
            SELECT dp.user_id, dp.doctor_code, p.full_name, p.email, p.phone,
                   dp.specialization, dp.qualifications, dp.license_number,
                   dp.experience_years, dp.languages, dp.consultation_fee_pkr,
                   dp.clinic_city, dp.bio, dp.is_available, dp.approval_status,
                   dp.created_at, dp.approved_at
            FROM public.doctor_profiles dp
            JOIN public.profiles p ON p.id = dp.user_id
            ORDER BY
                CASE dp.approval_status WHEN 'pending' THEN 1 WHEN 'approved' THEN 2 ELSE 3 END ASC,
                dp.created_at DESC
            """
        ).fetchall()
    for r in rows:
        r["user_id"] = str(r["user_id"])
    return {"doctors": rows}


@router.post("/doctors/{doctor_id}/approval")
def set_doctor_approval(
    doctor_id: str,
    payload: DoctorApprovalRequest,
    admin: dict[str, Any] = Depends(require_admin),
):
    now = datetime.now(timezone.utc)
    with db_connection() as conn:
        row = conn.execute(
            """
            UPDATE public.doctor_profiles
            SET approval_status = %s,
                approved_by = %s,
                approved_at = %s
            WHERE user_id = %s
            RETURNING user_id, doctor_code, approval_status
            """,
            (payload.status, admin["id"], now, doctor_id),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Doctor account not found.")

        conn.execute(
            """
            INSERT INTO public.audit_logs (actor_id, action, resource_type, resource_id, details)
            VALUES (%s, %s, 'doctor_profile', %s, %s::jsonb)
            """,
            (admin["id"], f"doctor_{payload.status}", doctor_id, json.dumps({"status": payload.status})),
        )
        notif = conn.execute(
            """
            INSERT INTO public.notifications (user_id, type, title, body, payload)
            VALUES (%s, 'doctor_approval', %s, %s, %s::jsonb)
            RETURNING id, user_id, type, title, body, payload, is_read, created_at
            """,
            (
                doctor_id,
                f"Doctor account {payload.status}",
                (
                    "Your TeleACTIV doctor account has been approved! Patients can now discover your profile and send consultation requests."
                    if payload.status == "approved"
                    else "Your TeleACTIV doctor account application was not approved. Please contact administration."
                ),
                json.dumps({"approval_status": payload.status}),
            ),
        ).fetchone()
        notif["id"] = str(notif["id"])
        notif["user_id"] = str(notif["user_id"])
        broker.publish(doctor_id, "notification", notif)

    row["user_id"] = str(row["user_id"])
    return {"message": f"Doctor status updated to {payload.status}.", "doctor": row}
