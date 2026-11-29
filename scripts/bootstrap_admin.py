"""
scripts/bootstrap_admin.py — One-time admin account creation for production.

Reads credentials from env vars. Never commit passwords. Run once after deploy:

    ADMIN_BOOTSTRAP_USERNAME=admin \
    ADMIN_BOOTSTRAP_PASSWORD=<strong-password> \
    ADMIN_BOOTSTRAP_EMAIL=admin@example.com \
    python -m scripts.bootstrap_admin

Safe to run again: exits early if the username already exists.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.app.auth import database as auth_db
from backend.app.auth.permissions import Role
from backend.app.auth.security import hash_password
from backend.app.core.env import load_project_env

load_project_env()

MIN_PASSWORD_LEN = 12
INSECURE = {"password", "admin", "123456", "slotwise", "admin123", "administrator"}


def main() -> int:
    username = os.getenv("ADMIN_BOOTSTRAP_USERNAME", "").strip()
    password = os.getenv("ADMIN_BOOTSTRAP_PASSWORD", "").strip()
    email = os.getenv("ADMIN_BOOTSTRAP_EMAIL", "").strip()
    full_name = os.getenv("ADMIN_BOOTSTRAP_FULL_NAME", username).strip() or username

    if not username:
        print("ERROR: ADMIN_BOOTSTRAP_USERNAME is not set.", file=sys.stderr)
        return 1
    if not password:
        print("ERROR: ADMIN_BOOTSTRAP_PASSWORD is not set.", file=sys.stderr)
        return 1
    if len(password) < MIN_PASSWORD_LEN:
        print(f"ERROR: Password must be at least {MIN_PASSWORD_LEN} characters.", file=sys.stderr)
        return 1
    if password.lower() in INSECURE:
        print("ERROR: Password is too common. Choose a stronger password.", file=sys.stderr)
        return 1

    auth_db.init_auth_tables()

    existing = auth_db.get_user_by_username(username)
    if existing:
        print(f"User '{username}' already exists (role={existing['role']}). Nothing changed.")
        return 0

    auth_db.create_user(
        username,
        hash_password(password),
        Role.ADMIN.value,
        full_name=full_name,
        email=email or None,
    )
    user = auth_db.get_user_by_username(username)
    if user and user.get("status") != "active":
        auth_db.set_user_status(user["id"], "active")

    print(f"Admin user '{username}' created successfully.")
    print(f"  DB:    {auth_db.AUTH_DB_PATH.resolve()}")
    print(f"  Role:  {Role.ADMIN.value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
