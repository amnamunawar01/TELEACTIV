"""Authentication & Role-Based Access Control (RBAC).

Supports:
- ``AUTH_MODE=supabase``: real Supabase GoTrue sign-up, login, refresh, and JWT verification.
- ``AUTH_MODE=local``: local PostgreSQL auth.users + Argon2 + HS256 JWT (used for offline testing).
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
import jwt
from fastapi import Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash

from app.core.config import get_settings
from app.db.pool import db_connection

password_hasher = PasswordHash.recommended()
bearer_scheme = HTTPBearer(auto_error=False)


def _create_local_tokens(user_id: str, role: str, email: str) -> dict[str, Any]:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    access_exp = now + timedelta(hours=8)
    refresh_exp = now + timedelta(days=14)
    access_token = jwt.encode(
        {
            "sub": user_id,
            "role": "authenticated",
            "app_role": role,
            "email": email,
            "type": "access",
            "iat": int(now.timestamp()),
            "exp": int(access_exp.timestamp()),
        },
        settings.local_jwt_secret,
        algorithm="HS256",
    )
    refresh_token = jwt.encode(
        {
            "sub": user_id,
            "app_role": role,
            "email": email,
            "type": "refresh",
            "iat": int(now.timestamp()),
            "exp": int(refresh_exp.timestamp()),
        },
        settings.local_jwt_secret,
        algorithm="HS256",
    )
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_in": 8 * 3600,
    }


def decode_access_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    try:
        if settings.auth_mode == "local":
            payload = jwt.decode(token, settings.local_jwt_secret, algorithms=["HS256"])
            if payload.get("type") != "access":
                raise jwt.InvalidTokenError("Not an access token")
            return payload

        # Supabase mode: verify JWT using SUPABASE_JWT_SECRET if configured, or Supabase /auth/v1/user
        if settings.supabase_jwt_secret:
            return jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                options={"verify_aud": False},
            )
        if settings.supabase_url and settings.supabase_anon_key:
            with httpx.Client(timeout=8) as client:
                resp = client.get(
                    f"{settings.supabase_url}/auth/v1/user",
                    headers={
                        "apikey": settings.supabase_anon_key,
                        "Authorization": f"Bearer {token}",
                    },
                )
            if resp.status_code != 200:
                raise jwt.InvalidTokenError("Supabase rejected token")
            user_data = resp.json()
            return {"sub": user_data["id"], "email": user_data.get("email")}
        raise RuntimeError("Supabase auth configuration is incomplete.")
    except (jwt.InvalidTokenError, KeyError, ValueError, httpx.HTTPError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )


def register_auth_user(email: str, password: str, full_name: str, role: str) -> tuple[str, dict[str, Any]]:
    settings = get_settings()
    email_clean = email.strip().lower()

    if settings.auth_mode == "local":
        uid = str(uuid.uuid4())
        with db_connection() as conn:
            existing = conn.execute("SELECT id FROM auth.users WHERE email = %s", (email_clean,)).fetchone()
            if existing:
                raise HTTPException(status_code=409, detail="An account with this email already exists.")
            conn.execute(
                """
                INSERT INTO auth.users (id, email, encrypted_password, raw_user_meta_data)
                VALUES (%s, %s, %s, %s::jsonb)
                """,
                (
                    uid,
                    email_clean,
                    password_hasher.hash(password),
                    json.dumps({"full_name": full_name, "role": role}),
                ),
            )
        tokens = _create_local_tokens(uid, role, email_clean)
        return uid, tokens

    # Supabase mode
    if not settings.supabase_url or not settings.supabase_anon_key:
        raise HTTPException(status_code=503, detail="Supabase Auth is not configured on the server.")

    with httpx.Client(timeout=12) as client:
        # Use service_role admin API if available so email_confirm=True for seamless UX, else public signup
        if settings.supabase_service_role_key:
            create_resp = client.post(
                f"{settings.supabase_url}/auth/v1/admin/users",
                headers={
                    "apikey": settings.supabase_service_role_key,
                    "Authorization": f"Bearer {settings.supabase_service_role_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "email": email_clean,
                    "password": password,
                    "email_confirm": True,
                    "user_metadata": {"full_name": full_name, "role": role},
                },
            )
            if create_resp.status_code in (400, 422):
                msg = create_resp.json().get("msg") or create_resp.json().get("message") or "Could not create account."
                if "already" in msg.lower() or "registered" in msg.lower():
                    raise HTTPException(status_code=409, detail="An account with this email already exists.")
                raise HTTPException(status_code=400, detail=msg)
            create_resp.raise_for_status()
            uid = str(create_resp.json()["id"])
            tokens = login_auth_user(email_clean, password)[1]
            return uid, tokens

        signup_resp = client.post(
            f"{settings.supabase_url}/auth/v1/signup",
            headers={"apikey": settings.supabase_anon_key, "Content-Type": "application/json"},
            json={
                "email": email_clean,
                "password": password,
                "data": {"full_name": full_name, "role": role},
            },
        )
        if signup_resp.status_code >= 400:
            detail = signup_resp.json().get("msg") or signup_resp.json().get("error_description") or "Registration failed."
            code = 409 if "already" in detail.lower() else 400
            raise HTTPException(status_code=code, detail=detail)
        data = signup_resp.json()
        user_obj = data.get("user") or data
        uid = str(user_obj["id"])
        tokens = {
            "access_token": data.get("access_token") or "",
            "refresh_token": data.get("refresh_token") or "",
            "token_type": "bearer",
            "expires_in": data.get("expires_in") or 3600,
        }
        return uid, tokens


def login_auth_user(email: str, password: str) -> tuple[str, dict[str, Any]]:
    settings = get_settings()
    email_clean = email.strip().lower()

    if settings.auth_mode == "local":
        with db_connection() as conn:
            row = conn.execute(
                """
                SELECT u.id, u.encrypted_password, p.role
                FROM auth.users u
                LEFT JOIN public.profiles p ON p.id = u.id
                WHERE u.email = %s
                """,
                (email_clean,),
            ).fetchone()
        if not row or not password_hasher.verify(password, row["encrypted_password"]):
            raise HTTPException(status_code=401, detail="Incorrect email or password.")
        uid = str(row["id"])
        role = row["role"] or "patient"
        return uid, _create_local_tokens(uid, role, email_clean)

    if not settings.supabase_url or not settings.supabase_anon_key:
        raise HTTPException(status_code=503, detail="Supabase Auth is not configured on the server.")
    with httpx.Client(timeout=12) as client:
        resp = client.post(
            f"{settings.supabase_url}/auth/v1/token?grant_type=password",
            headers={"apikey": settings.supabase_anon_key, "Content-Type": "application/json"},
            json={"email": email_clean, "password": password},
        )
    if resp.status_code >= 400:
        raise HTTPException(status_code=401, detail="Incorrect email or password.")
    data = resp.json()
    uid = str(data["user"]["id"])
    return uid, {
        "access_token": data["access_token"],
        "refresh_token": data.get("refresh_token", ""),
        "token_type": "bearer",
        "expires_in": data.get("expires_in", 3600),
    }


def refresh_auth_session(refresh_token: str) -> dict[str, Any]:
    settings = get_settings()
    if settings.auth_mode == "local":
        try:
            payload = jwt.decode(refresh_token, settings.local_jwt_secret, algorithms=["HS256"])
            if payload.get("type") != "refresh":
                raise jwt.InvalidTokenError("Not a refresh token")
            return _create_local_tokens(payload["sub"], payload.get("app_role", "patient"), payload.get("email", ""))
        except jwt.InvalidTokenError:
            raise HTTPException(status_code=401, detail="Refresh token is invalid or expired.")

    with httpx.Client(timeout=10) as client:
        resp = client.post(
            f"{settings.supabase_url}/auth/v1/token?grant_type=refresh_token",
            headers={"apikey": settings.supabase_anon_key, "Content-Type": "application/json"},
            json={"refresh_token": refresh_token},
        )
    if resp.status_code >= 400:
        raise HTTPException(status_code=401, detail="Refresh token is invalid or expired.")
    data = resp.json()
    return {
        "access_token": data["access_token"],
        "refresh_token": data.get("refresh_token", refresh_token),
        "token_type": "bearer",
        "expires_in": data.get("expires_in", 3600),
    }


def _load_user_profile(user_id: str) -> dict[str, Any]:
    with db_connection() as conn:
        profile = conn.execute(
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
    if not profile:
        raise HTTPException(status_code=401, detail="User profile not found. Please sign in again.")
    profile["id"] = str(profile["id"])
    return profile


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict[str, Any]:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_access_token(credentials.credentials)
    return _load_user_profile(str(payload["sub"]))


def get_current_user_from_token_param(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    token: str | None = Query(default=None),
) -> dict[str, Any]:
    """Used by EventSource (SSE) endpoints where custom Authorization headers are unavailable."""
    raw = credentials.credentials if credentials and credentials.credentials else token
    if not raw:
        raise HTTPException(status_code=401, detail="Authentication required.")
    payload = decode_access_token(raw)
    return _load_user_profile(str(payload["sub"]))


def require_patient(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    if user["role"] != "patient":
        raise HTTPException(status_code=403, detail="This resource is restricted to patient accounts.")
    return user


def require_doctor(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    if user["role"] != "doctor":
        raise HTTPException(status_code=403, detail="This resource is restricted to doctor accounts.")
    return user


def require_approved_doctor(user: dict[str, Any] = Depends(require_doctor)) -> dict[str, Any]:
    if user.get("approval_status") != "approved":
        raise HTTPException(
            status_code=403,
            detail="Your doctor account is awaiting administrator approval before handling consultations.",
        )
    return user


def require_admin(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Administrator access required.")
    return user
