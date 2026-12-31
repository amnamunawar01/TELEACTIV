"""Patient conversation, AI triage chat, assessment history, and downloadable summary endpoints."""
from __future__ import annotations

import json
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import PlainTextResponse

from app.core.security import require_patient
from app.db.pool import db_connection
from app.schemas.models import (
    ConversationCreateRequest,
    ConversationRenameRequest,
    SendMessageRequest,
)
from app.triage.engine import process_chat_turn

router = APIRouter(prefix="/api", tags=["chat-and-triage"])


def _serialize_conversation(row: dict[str, Any]) -> dict[str, Any]:
    out = dict(row)
    out["id"] = str(out["id"])
    out["patient_id"] = str(out["patient_id"])
    return out


def _serialize_assessment(row: dict[str, Any]) -> dict[str, Any]:
    out = dict(row)
    out["id"] = str(out["id"])
    out["patient_id"] = str(out["patient_id"])
    out["conversation_id"] = str(out["conversation_id"]) if out.get("conversation_id") else None
    return out


def _format_symptoms_summary(state: dict[str, Any]) -> str:
    parts: list[str] = []
    symptoms = state.get("symptoms") or []
    if symptoms:
        parts.append(", ".join(symptoms))
    if state.get("duration"):
        parts.append(f"duration: {state['duration']}")
    if state.get("severity"):
        parts.append(f"severity: {state['severity']}")
    denied = state.get("denied_symptoms") or []
    if denied:
        parts.append(f"denied: {', '.join(denied[:4])}")
    return "; ".join(parts) if parts else "General health concern"


@router.get("/conversations")
def list_conversations(
    q: str = Query(default="", max_length=100),
    user: dict[str, Any] = Depends(require_patient),
):
    search = q.strip()
    with db_connection(user_id=user["id"]) as conn:
        if search:
            like = f"%{search}%"
            rows = conn.execute(
                """
                SELECT id, patient_id, title, title_is_custom, language, status, urgency,
                       recommended_specialty, symptom_state, emergency_flags, triage_summary,
                       created_at, updated_at
                FROM public.conversations
                WHERE patient_id = %s AND is_deleted = FALSE
                  AND (title ILIKE %s OR symptom_state::text ILIKE %s OR COALESCE(urgency, '') ILIKE %s)
                ORDER BY updated_at DESC
                LIMIT 100
                """,
                (user["id"], like, like, like),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, patient_id, title, title_is_custom, language, status, urgency,
                       recommended_specialty, symptom_state, emergency_flags, triage_summary,
                       created_at, updated_at
                FROM public.conversations
                WHERE patient_id = %s AND is_deleted = FALSE
                ORDER BY updated_at DESC
                LIMIT 100
                """,
                (user["id"],),
            ).fetchall()
    return {"conversations": [_serialize_conversation(r) for r in rows]}


@router.post("/conversations", status_code=201)
def create_conversation(
    payload: ConversationCreateRequest | None = None,
    user: dict[str, Any] = Depends(require_patient),
):
    title = (payload.title.strip() if payload and payload.title else "New health chat")
    title_is_custom = bool(payload and payload.title)
    lang = (payload.language if payload and payload.language else user.get("preferred_language") or "en")
    conv_id = str(uuid.uuid4())
    with db_connection(user_id=user["id"]) as conn:
        row = conn.execute(
            """
            INSERT INTO public.conversations (id, patient_id, title, title_is_custom, language)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id, patient_id, title, title_is_custom, language, status, urgency,
                      recommended_specialty, symptom_state, emergency_flags, triage_summary,
                      created_at, updated_at
            """,
            (conv_id, user["id"], title, title_is_custom, lang),
        ).fetchone()
    return {"conversation": _serialize_conversation(row)}


@router.get("/conversations/{conversation_id}")
def get_conversation(
    conversation_id: str,
    user: dict[str, Any] = Depends(require_patient),
):
    with db_connection(user_id=user["id"]) as conn:
        conv = conn.execute(
            """
            SELECT id, patient_id, title, title_is_custom, language, status, urgency,
                   recommended_specialty, symptom_state, emergency_flags, triage_summary,
                   created_at, updated_at
            FROM public.conversations
            WHERE id = %s AND patient_id = %s AND is_deleted = FALSE
            """,
            (conversation_id, user["id"]),
        ).fetchone()
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        msgs = conn.execute(
            """
            SELECT id, conversation_id, role, content, language, metadata, created_at
            FROM public.conversation_messages
            WHERE conversation_id = %s
            ORDER BY created_at ASC
            """,
            (conversation_id,),
        ).fetchall()
    for m in msgs:
        m["id"] = str(m["id"])
        m["conversation_id"] = str(m["conversation_id"])
    return {"conversation": _serialize_conversation(conv), "messages": msgs}


@router.patch("/conversations/{conversation_id}")
def rename_conversation(
    conversation_id: str,
    payload: ConversationRenameRequest,
    user: dict[str, Any] = Depends(require_patient),
):
    new_title = payload.title.strip()
    with db_connection(user_id=user["id"]) as conn:
        conv = conn.execute(
            """
            UPDATE public.conversations
            SET title = %s, title_is_custom = TRUE
            WHERE id = %s AND patient_id = %s AND is_deleted = FALSE
            RETURNING id, patient_id, title, title_is_custom, language, status, urgency,
                      recommended_specialty, symptom_state, emergency_flags, triage_summary,
                      created_at, updated_at
            """,
            (new_title, conversation_id, user["id"]),
        ).fetchone()
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        conn.execute(
            "UPDATE public.assessments SET title = %s WHERE conversation_id = %s AND patient_id = %s",
            (new_title, conversation_id, user["id"]),
        )
    return {"conversation": _serialize_conversation(conv)}


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: str,
    user: dict[str, Any] = Depends(require_patient),
):
    """Delete chat from patient view while preserving any record already shared with a doctor."""
    with db_connection(user_id=user["id"]) as conn:
        conv = conn.execute(
            "SELECT id FROM public.conversations WHERE id = %s AND patient_id = %s AND is_deleted = FALSE",
            (conversation_id, user["id"]),
        ).fetchone()
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found.")

        shared_count = conn.execute(
            "SELECT COUNT(*) AS c FROM public.consultation_requests WHERE conversation_id = %s AND patient_id = %s",
            (conversation_id, user["id"]),
        ).fetchone()["c"]

        if shared_count > 0:
            # Soft-delete so doctor-shared consultation snapshot & linkage stay intact
            conn.execute(
                "UPDATE public.conversations SET is_deleted = TRUE, deleted_at = NOW() WHERE id = %s AND patient_id = %s",
                (conversation_id, user["id"]),
            )
            return {
                "message": "Conversation removed from your chats. Shared consultation summaries sent to doctors are preserved.",
                "preserved_for_doctor": True,
            }

        conn.execute("DELETE FROM public.conversations WHERE id = %s AND patient_id = %s", (conversation_id, user["id"]))
        return {"message": "Conversation deleted.", "preserved_for_doctor": False}


@router.post("/conversations/{conversation_id}/messages")
def send_message(
    conversation_id: str,
    payload: SendMessageRequest,
    user: dict[str, Any] = Depends(require_patient),
):
    content = payload.content.strip()
    if not content:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    with db_connection(user_id=user["id"]) as conn:
        conv = conn.execute(
            """
            SELECT id, patient_id, title, title_is_custom, language, status, urgency,
                   recommended_specialty, symptom_state, emergency_flags, triage_summary
            FROM public.conversations
            WHERE id = %s AND patient_id = %s AND is_deleted = FALSE
            """,
            (conversation_id, user["id"]),
        ).fetchone()
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found.")

        prior_msgs = conn.execute(
            """
            SELECT role, content, language, metadata
            FROM public.conversation_messages
            WHERE conversation_id = %s
            ORDER BY created_at ASC
            """,
            (conversation_id,),
        ).fetchall()

        result = process_chat_turn(
            conversation_messages=prior_msgs,
            latest_user_message=content,
            existing_state=conv.get("symptom_state") or {},
            existing_flags=conv.get("emergency_flags") or [],
            profile=user,
            use_external_ai=payload.use_external_ai,
        )

        # Persist user message
        user_msg = conn.execute(
            """
            INSERT INTO public.conversation_messages (conversation_id, role, content, language, metadata)
            VALUES (%s, 'user', %s, %s, '{}'::jsonb)
            RETURNING id, conversation_id, role, content, language, metadata, created_at
            """,
            (conversation_id, content, result["language"]),
        ).fetchone()

        assistant_meta = {
            "quick_replies": result.get("quick_replies") or [],
            "asked_slot": result.get("asked_slot"),
            "probe_symptoms": result.get("probe_symptoms") or [],
            "urgency": result.get("urgency"),
            "is_suicide_crisis": result.get("is_suicide_crisis", False),
            "emergency_flags": result.get("emergency_flags") or [],
            "triage_summary": result.get("triage_summary") or {},
            "recommended_specialty": result.get("recommended_specialty"),
            "provider": result.get("provider"),
        }
        assistant_msg = conn.execute(
            """
            INSERT INTO public.conversation_messages (conversation_id, role, content, language, metadata)
            VALUES (%s, 'assistant', %s, %s, %s::jsonb)
            RETURNING id, conversation_id, role, content, language, metadata, created_at
            """,
            (conversation_id, result["reply"], result["language"], json.dumps(assistant_meta)),
        ).fetchone()

        new_title = conv["title"] if conv["title_is_custom"] else result["chat_title"]
        updated_conv = conn.execute(
            """
            UPDATE public.conversations
            SET title = %s,
                language = %s,
                status = %s,
                urgency = %s,
                recommended_specialty = %s,
                symptom_state = %s::jsonb,
                emergency_flags = %s::jsonb,
                triage_summary = %s::jsonb
            WHERE id = %s AND patient_id = %s
            RETURNING id, patient_id, title, title_is_custom, language, status, urgency,
                      recommended_specialty, symptom_state, emergency_flags, triage_summary,
                      created_at, updated_at
            """,
            (
                new_title,
                result["language"],
                result["status"],
                result["urgency"],
                result["recommended_specialty"],
                json.dumps(result["symptom_state"]),
                json.dumps(result["emergency_flags"]),
                json.dumps(result["triage_summary"]),
                conversation_id,
                user["id"],
            ),
        ).fetchone()

        assessment_row = None
        if result["urgency"]:
            triage_sum = result.get("triage_summary") or {}
            assessment_row = conn.execute(
                """
                INSERT INTO public.assessments (
                    patient_id, conversation_id, title, urgency, symptoms_summary,
                    symptom_state, emergency_flags, reason, next_steps, warning_signs,
                    recommended_specialty, rule_urgency, ml_urgency, ml_confidence,
                    ai_urgency, model_version
                )
                VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s, %s::jsonb, %s::jsonb, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (conversation_id) WHERE conversation_id IS NOT NULL
                DO UPDATE SET
                    title = EXCLUDED.title,
                    urgency = EXCLUDED.urgency,
                    symptoms_summary = EXCLUDED.symptoms_summary,
                    symptom_state = EXCLUDED.symptom_state,
                    emergency_flags = EXCLUDED.emergency_flags,
                    reason = EXCLUDED.reason,
                    next_steps = EXCLUDED.next_steps,
                    warning_signs = EXCLUDED.warning_signs,
                    recommended_specialty = EXCLUDED.recommended_specialty,
                    rule_urgency = EXCLUDED.rule_urgency,
                    ml_urgency = EXCLUDED.ml_urgency,
                    ml_confidence = EXCLUDED.ml_confidence,
                    ai_urgency = EXCLUDED.ai_urgency,
                    model_version = EXCLUDED.model_version
                RETURNING *
                """,
                (
                    user["id"],
                    conversation_id,
                    new_title,
                    result["urgency"],
                    _format_symptoms_summary(result["symptom_state"]),
                    json.dumps(result["symptom_state"]),
                    json.dumps(result["emergency_flags"]),
                    triage_sum.get("reason") or "",
                    json.dumps(triage_sum.get("next_steps") or []),
                    json.dumps(triage_sum.get("warning_signs") or []),
                    result.get("recommended_specialty") or "General Physician",
                    result.get("rule_urgency"),
                    result.get("ml_urgency"),
                    result.get("ml_confidence"),
                    result.get("ai_urgency"),
                    result.get("model_version"),
                ),
            ).fetchone()

    for m in (user_msg, assistant_msg):
        m["id"] = str(m["id"])
        m["conversation_id"] = str(m["conversation_id"])

    return {
        "conversation": _serialize_conversation(updated_conv),
        "user_message": user_msg,
        "assistant_message": assistant_msg,
        "assessment": _serialize_assessment(assessment_row) if assessment_row else None,
        "triage": {
            "urgency": result["urgency"],
            "status": result["status"],
            "emergency_flags": result["emergency_flags"],
            "is_suicide_crisis": result["is_suicide_crisis"],
            "recommended_specialty": result["recommended_specialty"],
            "quick_replies": result["quick_replies"],
            "triage_summary": result["triage_summary"],
            "provider": result["provider"],
        },
    }


@router.get("/assessments")
def list_assessments(user: dict[str, Any] = Depends(require_patient)):
    with db_connection(user_id=user["id"]) as conn:
        rows = conn.execute(
            """
            SELECT a.*, c.is_deleted AS conversation_deleted
            FROM public.assessments a
            LEFT JOIN public.conversations c ON c.id = a.conversation_id
            WHERE a.patient_id = %s
            ORDER BY a.updated_at DESC
            LIMIT 100
            """,
            (user["id"],),
        ).fetchall()
    return {"assessments": [_serialize_assessment(r) for r in rows]}


@router.get("/assessments/{assessment_id}/export", response_class=PlainTextResponse)
def export_assessment_summary(
    assessment_id: str,
    user: dict[str, Any] = Depends(require_patient),
):
    """Downloadable plain-text/Markdown triage summary report for the patient."""
    with db_connection(user_id=user["id"]) as conn:
        row = conn.execute(
            "SELECT * FROM public.assessments WHERE id = %s AND patient_id = %s",
            (assessment_id, user["id"]),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Assessment not found.")

    state = row.get("symptom_state") or {}
    next_steps = "\n".join(f"- {s}" for s in (row.get("next_steps") or []))
    warnings = "\n".join(f"- {w}" for w in (row.get("warning_signs") or []))
    flags = ", ".join(row.get("emergency_flags") or []) or "None"

    report = (
        f"# TeleACTIV Preliminary Triage Summary\n\n"
        f"**Topic:** {row['title']}\n"
        f"**Date:** {row['updated_at']}\n"
        f"**Urgency Category:** {row['urgency']}\n"
        f"**Recommended Specialist:** {row['recommended_specialty']}\n\n"
        f"## Reported Symptoms\n"
        f"- Summary: {row['symptoms_summary']}\n"
        f"- Present Symptoms: {', '.join(state.get('symptoms') or []) or 'N/A'}\n"
        f"- Denied Symptoms: {', '.join(state.get('denied_symptoms') or []) or 'None recorded'}\n"
        f"- Duration: {state.get('duration') or 'Not specified'}\n"
        f"- Severity: {state.get('severity') or 'Not specified'}\n"
        f"- Emergency Flags: {flags}\n\n"
        f"## Assessment Rationale\n"
        f"{row['reason']}\n\n"
        f"## Recommended Next Steps\n"
        f"{next_steps or '- Consult a healthcare professional.'}\n\n"
        f"## Warning Signs to Watch For\n"
        f"{warnings or '- Seek immediate emergency care if symptoms suddenly worsen.'}\n\n"
        f"---\n"
        f"Disclaimer: This is a preliminary AI-assisted triage summary, NOT a medical diagnosis or prescription.\n"
    )
    return PlainTextResponse(
        content=report,
        headers={"Content-Disposition": f'attachment; filename="teleactiv-triage-{assessment_id[:8]}.md"'},
    )
