"""
backend/app/core/db.py — SQLAlchemy Engine factory for PostgreSQL & SQLite.

In production, DATABASE_URL points to managed PostgreSQL.
In local development and tests, DATABASE_URL is unset and SQLite files
under DATA_DIR (or monkeypatched AUTH_DB_PATH / DB_PATH) are used.
"""
from __future__ import annotations

import logging
import os
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine

from backend.app.core.env import get_clean_env

logger = logging.getLogger(__name__)

_ENGINE_CACHE: dict[str, Engine] = {}


def normalize_database_url(raw_url: str) -> str:
    """Normalize postgres:// URLs (used by some PaaS hosts) for SQLAlchemy."""
    url = raw_url.strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        # Prefer psycopg2 if installed, otherwise psycopg (v3)
        try:
            import psycopg2  # noqa: F401
            return "postgresql+psycopg2://" + url[len("postgresql://") :]
        except ImportError:
            try:
                import psycopg  # noqa: F401
                return "postgresql+psycopg://" + url[len("postgresql://") :]
            except ImportError:
                return url
    return url


def get_database_url(sqlite_path: Path | None = None) -> str:
    """Return DATABASE_URL if configured, otherwise a SQLite URL for sqlite_path."""
    env_url = get_clean_env("DATABASE_URL")
    if env_url:
        return normalize_database_url(env_url)
    if sqlite_path is None:
        data_dir = Path(os.getenv("DATA_DIR", "data"))
        sqlite_path = data_dir / "auth.db"
    sqlite_path.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{sqlite_path.resolve().as_posix()}"


def is_postgres_url(url: str) -> bool:
    return url.startswith("postgresql")


def get_engine(sqlite_path: Path | None = None) -> Engine:
    """Return a cached SQLAlchemy Engine for the resolved database URL."""
    url = get_database_url(sqlite_path)
    engine = _ENGINE_CACHE.get(url)
    if engine is not None:
        return engine

    if is_postgres_url(url):
        engine = create_engine(
            url,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=5,
            future=True,
        )
    else:
        engine = create_engine(
            url,
            connect_args={"check_same_thread": False},
            future=True,
        )

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):  # type: ignore[no-untyped-def]
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()

    _ENGINE_CACHE[url] = engine
    return engine


def utc_now_str() -> str:
    """ISO-like UTC timestamp string matching SQLite datetime('now') format."""
    return datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")


def check_db_connection(sqlite_path: Path | None = None) -> bool:
    """Execute a lightweight SELECT 1 to verify DB connectivity."""
    try:
        engine = get_engine(sqlite_path)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        logger.exception("Database health check failed")
        return False


def dispose_all_engines() -> None:
    """Dispose cached engines (useful in tests when swapping DB files)."""
    for eng in _ENGINE_CACHE.values():
        eng.dispose()
    _ENGINE_CACHE.clear()
