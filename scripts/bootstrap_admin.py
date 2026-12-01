"""
scripts/bootstrap_admin.py — Idempotent active-admin bootstrap for production.

Reads credentials from env vars. Never commit or log passwords.
Runs automatically on startup when no active admin exists, or manually:

    ADMIN_BOOTSTRAP_USERNAME=admin \
    ADMIN_BOOTSTRAP_PASSWORD=<strong-password> \
    ADMIN_BOOTSTRAP_EMAIL=admin@example.com \
    python -m scripts.bootstrap_admin

If a matching user by ADMIN_BOOTSTRAP_USERNAME or ADMIN_BOOTSTRAP_EMAIL already
exists (for example a pending Google/self-signup user), promotes it to active
admin and sets its password from ADMIN_BOOTSTRAP_PASSWORD.
"""
from __future__ import annotations

import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.app.auth import database as auth_db
from backend.app.auth.permissions import Role
from backend.app.auth.security import hash_password
from backend.app.core.env import load_project_env

load_project_env()

logger = logging.getLogger(__name__)

MIN_PASSWORD_LEN = 12
INSECURE = {"password", "admin", "123456", "slotwise", "admin123", "administrator"}


def _fail(message: str) -> int:
    logger.error("Admin bootstrap rejected: %s", message)
    print(f"ERROR: {message}", file=sys.stderr)
    return 1


def main() -> int:
    username = os.getenv("ADMIN_BOOTSTRAP_USERNAME", "").strip()
    password = os.getenv("ADMIN_BOOTSTRAP_PASSWORD", "").strip()
    email = os.getenv("ADMIN_BOOTSTRAP_EMAIL", "").strip().lower()
    explicit_full_name = os.getenv("ADMIN_BOOTSTRAP_FULL_NAME", "").strip()

    if not username and not email:
        return _fail("ADMIN_BOOTSTRAP_USERNAME (or ADMIN_BOOTSTRAP_EMAIL) is not set.")
    if not password:
        return _fail("ADMIN_BOOTSTRAP_PASSWORD is not set.")
    if len(password) < MIN_PASSWORD_LEN:
        return _fail(f"ADMIN_BOOTSTRAP_PASSWORD must be at least {MIN_PASSWORD_LEN} characters.")
    if password.lower() in INSECURE:
        return _fail("ADMIN_BOOTSTRAP_PASSWORD is too common. Choose a stronger password.")

    auth_db.init_auth_tables()

    by_username = auth_db.get_user_by_username(username) if username else None
    by_email = auth_db.get_user_by_email(email) if email else None
    target = by_username or by_email

    dialect = auth_db.get_auth_dialect()
    db_desc = f"sqlite ({auth_db.AUTH_DB_PATH.resolve()})" if dialect == "sqlite" else dialect

    if target is not None:
        is_already_active_admin = (
            target.get("role") == Role.ADMIN.value
            and target.get("status") == "active"
            and bool(target.get("is_active"))
        )
        if is_already_active_admin:
            logger.info(
                "Admin bootstrap skipped: user %r (id=%s) is already an active admin.",
                target["username"],
                target["id"],
            )
            print(f"User '{target['username']}' is already an active admin. Nothing changed.")
            return 0

        # Avoid colliding with a distinct row's unique email if username matched another row.
        promote_email = email if (email and (by_email is None or by_email["id"] == target["id"])) else None
        promote_full_name = explicit_full_name or target.get("full_name") or username or target["username"]
        auth_db.promote_to_active_admin(
            target["id"],
            hash_password(password),
            full_name=promote_full_name,
            email=promote_email,
        )
        logger.info(
            "Promoted existing user %r (id=%s, previous_status=%s, previous_role=%r) to active admin.",
            target["username"],
            target["id"],
            target.get("status"),
            target.get("role"),
        )
        print(f"Promoted existing user '{target['username']}' to active admin.")
        print(f"  DB:    {db_desc}")
        print(f"  Role:  {Role.ADMIN.value}")
        return 0

    if not username:
        return _fail("ADMIN_BOOTSTRAP_USERNAME is required when no existing account matches ADMIN_BOOTSTRAP_EMAIL.")

    full_name = explicit_full_name or username
    created = auth_db.create_user(
        username,
        hash_password(password),
        Role.ADMIN.value,
        full_name=full_name,
        email=email or None,
    )
    logger.info("Created active admin user %r (id=%s).", created["username"], created["id"])
    print(f"Admin user '{username}' created successfully.")
    print(f"  DB:    {db_desc}")
    print(f"  Role:  {Role.ADMIN.value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
