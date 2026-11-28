"""
backend/app/auth/database.py — SQLite tables for users and audit log.
"""
from __future__ import annotations

import logging
import os
import sqlite3
from pathlib import Path

from backend.app.core.env import PROJECT_ROOT, load_project_env

load_project_env()

logger = logging.getLogger(__name__)


def _resolve_default_auth_db() -> Path:
    explicit = os.getenv("AUTH_DB_PATH")
    if explicit:
        p = Path(explicit)
        return p if p.is_absolute() else (PROJECT_ROOT / p)
    data_dir = Path(os.getenv("DATA_DIR", "data"))
    if not data_dir.is_absolute():
        data_dir = PROJECT_ROOT / data_dir
    return data_dir / "auth.db"


AUTH_DB_PATH = _resolve_default_auth_db()


def get_auth_db() -> sqlite3.Connection:
    AUTH_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(AUTH_DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def verify_auth_schema(db_path: Path | None = None) -> None:
    """Fail loudly if the auth DB file or required tables are missing."""
    target = db_path or AUTH_DB_PATH
    if not target.exists():
        raise FileNotFoundError(f"Auth SQLite database not found at: {target.resolve()}")
    conn = sqlite3.connect(str(target))
    try:
        tables = {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        if "users" not in tables:
            raise RuntimeError(f"Required 'users' table is missing in {target.resolve()}")
    finally:
        conn.close()


def init_auth_tables():
    conn = get_auth_db()
    try:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL,
                is_active INTEGER DEFAULT 1,
                created_at TEXT DEFAULT (datetime('now')),
                updated_at TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                username TEXT,
                action TEXT NOT NULL,
                resource TEXT,
                outcome TEXT NOT NULL DEFAULT 'success',
                detail TEXT,
                ip_address TEXT,
                timestamp TEXT DEFAULT (datetime('now'))
            );

            CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_log(timestamp);
            CREATE INDEX IF NOT EXISTS idx_audit_user ON audit_log(user_id);
        """)
        conn.commit()
        logger.info("Auth tables initialised")
    finally:
        conn.close()


# ── User CRUD ──────────────────────────────────────────────────────────

def get_user_by_username(username: str) -> dict | None:
    conn = get_auth_db()
    try:
        row = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_user_by_id(user_id: int) -> dict | None:
    conn = get_auth_db()
    try:
        row = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def create_user(username: str, password_hash: str, role: str) -> dict:
    conn = get_auth_db()
    try:
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (?,?,?)",
            (username, password_hash, role),
        )
        conn.commit()
        return dict(conn.execute("SELECT * FROM users WHERE id=?", (cur.lastrowid,)).fetchone())
    finally:
        conn.close()


def list_users() -> list[dict]:
    conn = get_auth_db()
    try:
        rows = conn.execute(
            "SELECT id, username, role, is_active, created_at, updated_at FROM users ORDER BY id"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def count_users() -> int:
    conn = get_auth_db()
    try:
        return int(conn.execute("SELECT COUNT(*) FROM users").fetchone()[0])
    finally:
        conn.close()


def update_user_password(user_id: int, password_hash: str) -> dict | None:
    conn = get_auth_db()
    try:
        conn.execute(
            "UPDATE users SET password_hash=?, updated_at=datetime('now') WHERE id=?",
            (password_hash, user_id),
        )
        conn.commit()
        row = conn.execute(
            "SELECT id, username, role, is_active, created_at, updated_at FROM users WHERE id=?",
            (user_id,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def update_user(user_id: int, role: str | None = None, is_active: int | None = None) -> dict | None:
    conn = get_auth_db()
    try:
        parts, vals = [], []
        if role is not None:
            parts.append("role=?")
            vals.append(role)
        if is_active is not None:
            parts.append("is_active=?")
            vals.append(is_active)
        if not parts:
            return get_user_by_id(user_id)
        parts.append("updated_at=datetime('now')")
        vals.append(user_id)
        conn.execute(f"UPDATE users SET {', '.join(parts)} WHERE id=?", vals)
        conn.commit()
        row = conn.execute(
            "SELECT id, username, role, is_active, created_at, updated_at FROM users WHERE id=?",
            (user_id,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


# ── Audit log ──────────────────────────────────────────────────────────

def write_audit(
    user_id: int | None,
    username: str | None,
    action: str,
    resource: str | None = None,
    outcome: str = "success",
    detail: str | None = None,
    ip_address: str | None = None,
):
    """Write an audit entry.  Never include patient-identifying data."""
    conn = get_auth_db()
    try:
        conn.execute(
            "INSERT INTO audit_log (user_id, username, action, resource, outcome, detail, ip_address) "
            "VALUES (?,?,?,?,?,?,?)",
            (user_id, username, action, resource, outcome, detail, ip_address),
        )
        conn.commit()
    except Exception:
        logger.exception("Failed to write audit log")
    finally:
        conn.close()


def list_audit_entries(limit: int = 100, offset: int = 0) -> dict:
    conn = get_auth_db()
    try:
        total = conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
        rows = conn.execute(
            "SELECT * FROM audit_log ORDER BY timestamp DESC LIMIT ? OFFSET ?",
            (limit, offset),
        ).fetchall()
        return {"total": total, "entries": [dict(r) for r in rows]}
    finally:
        conn.close()
