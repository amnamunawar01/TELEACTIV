"""Shared pytest fixtures connecting to real PostgreSQL with full schema, RLS, and seed data."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("AUTH_MODE", "local")
os.environ.setdefault("LOCAL_JWT_SECRET", "pytest_local_secret_key_0123456789abcdef")
os.environ.setdefault("LLM_PROVIDER", "none")

from app.core.config import clear_settings_cache  # noqa: E402
from app.db.pool import close_pool  # noqa: E402
from app.main import create_app  # noqa: E402
from scripts.seed import seed_all  # noqa: E402


@pytest.fixture(scope="session")
def db_initialized():
    db_url = os.environ.get("DATABASE_URL")
    if not db_url:
        pytest.skip("DATABASE_URL not set; skipping database-backed tests.")
    clear_settings_cache()
    with psycopg.connect(db_url, autocommit=True) as conn:
        conn.execute("DROP SCHEMA IF EXISTS public CASCADE; CREATE SCHEMA public;")
        conn.execute("DROP SCHEMA IF EXISTS auth CASCADE;")
        for sql_file in ["database/local_auth_shim.sql", "database/schema.sql", "database/rls.sql"]:
            conn.execute((PROJECT_ROOT / sql_file).read_text(encoding="utf-8"))
    ids = seed_all()
    yield ids
    close_pool()


@pytest.fixture(scope="session")
def client(db_initialized):
    app = create_app()
    with TestClient(app) as tc:
        yield tc


def auth_headers(client: TestClient, email: str, password: str) -> dict[str, str]:
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, f"Login failed for {email}: {resp.text}"
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
