"""PostgreSQL connection pool with optional per-request RLS user context."""
from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.core.config import get_settings

_pool: ConnectionPool | None = None


def init_pool() -> ConnectionPool:
    global _pool
    if _pool is not None:
        return _pool
    settings = get_settings()
    if not settings.database_url:
        raise RuntimeError("DATABASE_URL is not configured in .env.")
    _pool = ConnectionPool(
        conninfo=settings.database_url,
        min_size=1,
        max_size=12,
        timeout=10,
        kwargs={"row_factory": dict_row, "autocommit": False},
        open=True,
    )
    return _pool


def close_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


@contextmanager
def db_connection(user_id: str | None = None) -> Iterator[psycopg.Connection]:
    """Yield a transactional database connection.

    When *user_id* is provided, sets PostgreSQL local role to ``authenticated`` and
    populates ``request.jwt.claim.sub`` inside the transaction so Supabase Row-Level
    Security (RLS) policies are enforced at the database layer as well as in FastAPI.
    """
    pool = init_pool()
    with pool.connection() as conn:
        try:
            if user_id:
                conn.execute("SET LOCAL ROLE authenticated")
                conn.execute(
                    "SELECT set_config('request.jwt.claim.sub', %s, true)",
                    (str(user_id),),
                )
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
