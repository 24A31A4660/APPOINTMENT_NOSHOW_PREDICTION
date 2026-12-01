"""
backend/app/auth/database.py — Auth & audit log persistence (SQLAlchemy: PostgreSQL or SQLite).
"""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

from sqlalchemy import and_, case, func, inspect, select, text
from sqlalchemy.engine import Engine

from backend.app.core.db import get_engine, utc_now_str
from backend.app.core.env import PROJECT_ROOT, get_clean_env, load_project_env
from backend.app.core.schema import audit_log_table, metadata, users_table

load_project_env()

logger = logging.getLogger(__name__)


def _resolve_default_auth_db() -> Path:
    explicit = os.getenv("AUTH_DB_PATH")
    if explicit:
        p = Path(explicit)
        return p if p.is_absolute() else (PROJECT_ROOT / p)
    data_dir_env = os.getenv("DATA_DIR", "")
    if data_dir_env:
        data_dir = Path(data_dir_env)
    else:
        data_dir = PROJECT_ROOT / "data"
    if not data_dir.is_absolute():
        data_dir = PROJECT_ROOT / data_dir
    return data_dir / "auth.db"


AUTH_DB_PATH = _resolve_default_auth_db()


def _auth_engine() -> Engine:
    return get_engine(AUTH_DB_PATH)


def get_auth_dialect() -> str:
    """Return the active auth database dialect name ('postgresql' or 'sqlite')."""
    return _auth_engine().dialect.name


def verify_auth_schema(db_path: Path | None = None) -> None:
    """Fail loudly if the auth DB file (when SQLite) or required tables are missing."""
    if not get_clean_env("DATABASE_URL"):
        target = db_path or AUTH_DB_PATH
        if not target.exists():
            raise FileNotFoundError(f"Auth SQLite database not found at: {target.resolve()}")
        engine = get_engine(target)
    else:
        engine = _auth_engine()

    tables = set(inspect(engine).get_table_names())
    if "users" not in tables:
        raise RuntimeError("Required 'users' table is missing in auth database")


def init_auth_tables() -> None:
    """Idempotently initialize users, audit_log, and any missing columns/indexes."""
    engine = _auth_engine()
    metadata.create_all(engine, tables=[users_table, audit_log_table])

    inspector = inspect(engine)
    existing_cols = {col["name"] for col in inspector.get_columns("users")}

    dialect = engine.dialect.name
    migrations: list[tuple[str, str]] = [
        ("full_name", "VARCHAR(150) NOT NULL DEFAULT ''"),
        ("email", "VARCHAR(254)"),
        ("status", "VARCHAR(30) NOT NULL DEFAULT 'active'"),
        ("requested_role", "VARCHAR(50)"),
        ("rejection_reason", "TEXT"),
        ("approved_by", "INTEGER"),
        ("approved_at", "VARCHAR(64)"),
    ]

    with engine.begin() as conn:
        for col_name, col_def in migrations:
            if col_name not in existing_cols:
                conn.execute(text(f"ALTER TABLE users ADD COLUMN {col_name} {col_def}"))

        if "status" not in existing_cols:
            conn.execute(
                text(
                    "UPDATE users "
                    "SET status = CASE WHEN COALESCE(is_active, 1) = 1 THEN 'active' ELSE 'suspended' END"
                )
            )

        if dialect == "sqlite":
            conn.execute(
                text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email_unique "
                    "ON users(lower(email)) WHERE email IS NOT NULL AND email != ''"
                )
            )
            conn.execute(text("CREATE INDEX IF NOT EXISTS idx_users_status ON users(status)"))
        else:
            conn.execute(
                text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email_unique "
                    "ON users (lower(email)) WHERE email IS NOT NULL AND email <> ''"
                )
            )
            conn.execute(text("CREATE INDEX IF NOT EXISTS idx_users_status ON users(status)"))

    logger.info("Auth tables initialised (%s)", dialect)


ACCOUNT_STATUSES = frozenset({"pending", "active", "rejected", "suspended"})

_PUBLIC_COLS = [
    users_table.c.id,
    users_table.c.username,
    users_table.c.full_name,
    users_table.c.email,
    users_table.c.role,
    users_table.c.requested_role,
    users_table.c.status,
    users_table.c.rejection_reason,
    users_table.c.approved_by,
    users_table.c.approved_at,
    users_table.c.is_active,
    users_table.c.created_at,
    users_table.c.updated_at,
]


def _row_to_dict(row: Any) -> dict | None:
    if row is None:
        return None
    return dict(row._mapping)


# ── User CRUD ──────────────────────────────────────────────────────────

def get_user_by_username(username: str) -> dict | None:
    engine = _auth_engine()
    with engine.connect() as conn:
        row = conn.execute(
            select(users_table).where(func.lower(users_table.c.username) == username.lower())
        ).first()
        return _row_to_dict(row)


def get_user_by_email(email: str) -> dict | None:
    cleaned = email.strip().lower()
    if not cleaned:
        return None
    engine = _auth_engine()
    with engine.connect() as conn:
        row = conn.execute(
            select(users_table).where(
                and_(
                    users_table.c.email.is_not(None),
                    users_table.c.email != "",
                    func.lower(users_table.c.email) == cleaned,
                )
            )
        ).first()
        return _row_to_dict(row)


def get_user_by_id(user_id: int) -> dict | None:
    engine = _auth_engine()
    with engine.connect() as conn:
        row = conn.execute(select(users_table).where(users_table.c.id == user_id)).first()
        return _row_to_dict(row)


def create_user(
    username: str,
    password_hash: str,
    role: str,
    full_name: str = "",
    email: str | None = None,
    status: str = "active",
    is_active: int = 1,
) -> dict:
    engine = _auth_engine()
    now = utc_now_str()
    clean_email = email.strip().lower() if email else None
    with engine.begin() as conn:
        res = conn.execute(
            users_table.insert().values(
                username=username,
                password_hash=password_hash,
                role=role,
                full_name=full_name,
                email=clean_email,
                status=status,
                is_active=is_active,
                created_at=now,
                updated_at=now,
            )
        )
        new_id = int(res.inserted_primary_key[0])
        row = conn.execute(select(*_PUBLIC_COLS).where(users_table.c.id == new_id)).first()
        return dict(row._mapping)  # type: ignore[union-attr]


def create_pending_signup(
    username: str,
    email: str,
    full_name: str,
    password_hash: str,
    requested_role: str | None = None,
) -> dict:
    """Create a pending registration with NO role and is_active=0."""
    engine = _auth_engine()
    now = utc_now_str()
    with engine.begin() as conn:
        res = conn.execute(
            users_table.insert().values(
                username=username,
                email=email.strip().lower(),
                full_name=full_name.strip(),
                password_hash=password_hash,
                role="",
                requested_role=requested_role,
                status="pending",
                is_active=0,
                created_at=now,
                updated_at=now,
            )
        )
        new_id = int(res.inserted_primary_key[0])
        row = conn.execute(select(*_PUBLIC_COLS).where(users_table.c.id == new_id)).first()
        return dict(row._mapping)  # type: ignore[union-attr]


def list_users() -> list[dict]:
    engine = _auth_engine()
    with engine.connect() as conn:
        rows = conn.execute(select(*_PUBLIC_COLS).order_by(users_table.c.id)).all()
        return [dict(r._mapping) for r in rows]


def list_signups(status_filter: str | None = None) -> list[dict]:
    engine = _auth_engine()
    u = users_table.alias("u")
    a = users_table.alias("a")
    stmt = select(
        u.c.id,
        u.c.username,
        u.c.full_name,
        u.c.email,
        u.c.role,
        u.c.requested_role,
        u.c.status,
        u.c.rejection_reason,
        u.c.approved_by,
        u.c.approved_at,
        u.c.is_active,
        u.c.created_at,
        u.c.updated_at,
        a.c.username.label("approved_by_username"),
    ).select_from(u.outerjoin(a, a.c.id == u.c.approved_by))

    if status_filter:
        stmt = stmt.where(u.c.status == status_filter).order_by(u.c.created_at.desc(), u.c.id.desc())
    else:
        pending_first = case((u.c.status == "pending", 0), else_=1)
        stmt = stmt.order_by(pending_first, u.c.created_at.desc(), u.c.id.desc())

    with engine.connect() as conn:
        rows = conn.execute(stmt).all()
        return [dict(r._mapping) for r in rows]


def approve_signup(user_id: int, assigned_role: str, admin_id: int) -> dict | None:
    engine = _auth_engine()
    now = utc_now_str()
    with engine.begin() as conn:
        res = conn.execute(
            users_table.update()
            .where(users_table.c.id == user_id)
            .values(
                role=assigned_role,
                status="active",
                is_active=1,
                rejection_reason=None,
                approved_by=admin_id,
                approved_at=now,
                updated_at=now,
            )
        )
        if res.rowcount == 0:
            return None
        row = conn.execute(select(*_PUBLIC_COLS).where(users_table.c.id == user_id)).first()
        return _row_to_dict(row)


def reject_signup(user_id: int, admin_id: int, reason: str | None = None) -> dict | None:
    engine = _auth_engine()
    now = utc_now_str()
    clean_reason = reason.strip() if reason else None
    with engine.begin() as conn:
        res = conn.execute(
            users_table.update()
            .where(users_table.c.id == user_id)
            .values(
                role="",
                status="rejected",
                is_active=0,
                rejection_reason=clean_reason,
                approved_by=admin_id,
                approved_at=now,
                updated_at=now,
            )
        )
        if res.rowcount == 0:
            return None
        row = conn.execute(select(*_PUBLIC_COLS).where(users_table.c.id == user_id)).first()
        return _row_to_dict(row)


def set_user_status(user_id: int, status_value: str) -> dict | None:
    if status_value not in ACCOUNT_STATUSES:
        raise ValueError(f"Unsupported account status: {status_value}")
    is_active = 1 if status_value == "active" else 0
    engine = _auth_engine()
    now = utc_now_str()
    with engine.begin() as conn:
        res = conn.execute(
            users_table.update()
            .where(users_table.c.id == user_id)
            .values(status=status_value, is_active=is_active, updated_at=now)
        )
        if res.rowcount == 0:
            return None
        row = conn.execute(select(*_PUBLIC_COLS).where(users_table.c.id == user_id)).first()
        return _row_to_dict(row)


def count_users() -> int:
    engine = _auth_engine()
    with engine.connect() as conn:
        return int(conn.execute(select(func.count()).select_from(users_table)).scalar_one())


def _active_admin_clause():
    return and_(
        users_table.c.role == "admin",
        users_table.c.status == "active",
        users_table.c.is_active == 1,
    )


def count_active_admins() -> int:
    """Return the count of active admin accounts."""
    engine = _auth_engine()
    with engine.connect() as conn:
        return int(
            conn.execute(
                select(func.count()).select_from(users_table).where(_active_admin_clause())
            ).scalar_one()
        )


def get_user_counts_summary() -> dict[str, Any]:
    """Return aggregate user counts by role and status (counts only, no PII/secrets)."""
    engine = _auth_engine()
    with engine.connect() as conn:
        total = int(conn.execute(select(func.count()).select_from(users_table)).scalar_one())
        active_admins = int(
            conn.execute(
                select(func.count()).select_from(users_table).where(_active_admin_clause())
            ).scalar_one()
        )
        role_rows = conn.execute(
            select(users_table.c.role, func.count()).group_by(users_table.c.role)
        ).all()
        status_rows = conn.execute(
            select(users_table.c.status, func.count()).group_by(users_table.c.status)
        ).all()
    return {
        "total": total,
        "active_admins": active_admins,
        "by_role": {(r or "<unassigned>"): int(c) for r, c in role_rows},
        "by_status": {(s or "<unknown>"): int(c) for s, c in status_rows},
    }


def promote_to_active_admin(
    user_id: int,
    password_hash: str,
    *,
    full_name: str | None = None,
    email: str | None = None,
) -> dict | None:
    """Promote an existing user row to an active admin and update its password hash."""
    engine = _auth_engine()
    now = utc_now_str()
    values: dict[str, Any] = {
        "role": "admin",
        "status": "active",
        "is_active": 1,
        "rejection_reason": None,
        "password_hash": password_hash,
        "updated_at": now,
    }
    if full_name and full_name.strip():
        values["full_name"] = full_name.strip()
    if email and email.strip():
        values["email"] = email.strip().lower()
    with engine.begin() as conn:
        res = conn.execute(
            users_table.update().where(users_table.c.id == user_id).values(**values)
        )
        if res.rowcount == 0:
            return None
        row = conn.execute(select(*_PUBLIC_COLS).where(users_table.c.id == user_id)).first()
        return _row_to_dict(row)


def update_user_password(user_id: int, password_hash: str) -> dict | None:
    engine = _auth_engine()
    now = utc_now_str()
    with engine.begin() as conn:
        conn.execute(
            users_table.update()
            .where(users_table.c.id == user_id)
            .values(password_hash=password_hash, updated_at=now)
        )
        row = conn.execute(select(*_PUBLIC_COLS).where(users_table.c.id == user_id)).first()
        return _row_to_dict(row)


def update_user(
    user_id: int,
    role: str | None = None,
    is_active: int | None = None,
    status: str | None = None,
) -> dict | None:
    engine = _auth_engine()
    values: dict[str, Any] = {}
    if role is not None:
        values["role"] = role
    if status is not None:
        values["status"] = status
        if is_active is None:
            is_active = 1 if status == "active" else 0
    if is_active is not None:
        values["is_active"] = is_active
        if status is None:
            values["status"] = "active" if is_active else "suspended"

    with engine.begin() as conn:
        if not values:
            row = conn.execute(select(*_PUBLIC_COLS).where(users_table.c.id == user_id)).first()
            return _row_to_dict(row)
        values["updated_at"] = utc_now_str()
        conn.execute(users_table.update().where(users_table.c.id == user_id).values(**values))
        row = conn.execute(select(*_PUBLIC_COLS).where(users_table.c.id == user_id)).first()
        return _row_to_dict(row)


# ── Audit log ──────────────────────────────────────────────────────────

def write_audit(
    user_id: int | None,
    username: str | None,
    action: str,
    resource: str | None = None,
    outcome: str = "success",
    detail: str | None = None,
    ip_address: str | None = None,
) -> None:
    """Write an audit entry.  Never include patient-identifying data."""
    engine = _auth_engine()
    try:
        with engine.begin() as conn:
            conn.execute(
                audit_log_table.insert().values(
                    user_id=user_id,
                    username=username,
                    action=action,
                    resource=resource,
                    outcome=outcome,
                    detail=detail,
                    ip_address=ip_address,
                    timestamp=utc_now_str(),
                )
            )
    except Exception:
        logger.exception("Failed to write audit log")


def list_audit_entries(limit: int = 100, offset: int = 0) -> dict:
    engine = _auth_engine()
    with engine.connect() as conn:
        total = int(conn.execute(select(func.count()).select_from(audit_log_table)).scalar_one())
        rows = conn.execute(
            select(audit_log_table)
            .order_by(audit_log_table.c.timestamp.desc(), audit_log_table.c.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()
        return {"total": total, "entries": [dict(r._mapping) for r in rows]}
