"""Notifications REST & Server-Sent Events (SSE) live stream endpoints."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.core.events import broker
from app.core.security import get_current_user, get_current_user_from_token_param
from app.db.pool import db_connection

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


@router.get("")
def list_notifications(user: dict[str, Any] = Depends(get_current_user)):
    with db_connection(user_id=user["id"]) as conn:
        rows = conn.execute(
            """
            SELECT id, user_id, type, title, body, payload, is_read, created_at
            FROM public.notifications
            WHERE user_id = %s
            ORDER BY created_at DESC
            LIMIT 50
            """,
            (user["id"],),
        ).fetchall()
    unread = 0
    for r in rows:
        r["id"] = str(r["id"])
        r["user_id"] = str(r["user_id"])
        if not r["is_read"]:
            unread += 1
    return {"notifications": rows, "unread_count": unread}


@router.post("/{notification_id}/read")
def mark_notification_read(
    notification_id: str,
    user: dict[str, Any] = Depends(get_current_user),
):
    with db_connection(user_id=user["id"]) as conn:
        conn.execute(
            "UPDATE public.notifications SET is_read = TRUE WHERE id = %s AND user_id = %s",
            (notification_id, user["id"]),
        )
    return {"ok": True}


@router.post("/read-all")
def mark_all_notifications_read(user: dict[str, Any] = Depends(get_current_user)):
    with db_connection(user_id=user["id"]) as conn:
        conn.execute("UPDATE public.notifications SET is_read = TRUE WHERE user_id = %s AND is_read = FALSE", (user["id"],))
    return {"ok": True}


@router.get("/stream")
async def stream_notifications(user: dict[str, Any] = Depends(get_current_user_from_token_param)):
    return StreamingResponse(
        broker.subscribe(user["id"]),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
