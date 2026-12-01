"""
scripts/seed_demo_users.py — Idempotent demo user seeder for SlotWise.

Reads passwords from environment / .env (DEMO_*_PASSWORD) and NEVER stores
plaintext passwords in source control.

Usage:
    python -m scripts.seed_demo_users
    python -m scripts.seed_demo_users --reset-passwords
    python -m scripts.seed_demo_users --generate-passwords
    python -m scripts.seed_demo_users --strict-db
"""
from __future__ import annotations

import argparse
import os
import secrets
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.app.auth import database as auth_db
from backend.app.auth.permissions import ROLE_PERMISSIONS, Role
from backend.app.auth.security import hash_password
from backend.app.core.config import settings
from backend.app.core.env import get_clean_env, load_project_env

DEMO_ACCOUNTS: list[tuple[str, Role, str]] = [
    ("admin", Role.ADMIN, "DEMO_ADMIN_PASSWORD"),
    ("clinician", Role.CLINICIAN, "DEMO_CLINICIAN_PASSWORD"),
    ("coordinator", Role.CARE_COORDINATOR, "DEMO_COORDINATOR_PASSWORD"),
    ("frontdesk", Role.FRONT_DESK, "DEMO_FRONTDESK_PASSWORD"),
    ("analyst", Role.ANALYST, "DEMO_ANALYST_PASSWORD"),
    ("viewer", Role.VIEWER, "DEMO_VIEWER_PASSWORD"),
]


class SeedError(RuntimeError):
    """Raised when prerequisites for seeding demo users are not met."""


def seed_demo_users(
    reset_passwords: bool = False,
    generate_passwords: bool = False,
    create_if_missing: bool = True,
    db_path: Path | None = None,
) -> list[dict[str, str]]:
    """
    Seed the six SlotWise demo accounts idempotently.

    Returns a list of result dicts containing username, role, status, and source.
    Raises SeedError if DB/table is missing (when create_if_missing=False) or
    if required DEMO_*_PASSWORD env vars are missing (unless generate_passwords=True).
    """
    load_project_env()

    orig_path = auth_db.AUTH_DB_PATH
    if db_path is not None:
        auth_db.AUTH_DB_PATH = db_path

    try:
        if create_if_missing:
            auth_db.init_auth_tables()

        try:
            auth_db.verify_auth_schema(auth_db.AUTH_DB_PATH)
        except (FileNotFoundError, RuntimeError) as exc:
            raise SeedError(str(exc)) from exc

        # Validate password availability up front so we fail loudly before partial writes
        resolved: list[tuple[str, Role, str, str, str | None]] = []
        missing_vars: list[str] = []

        for username, role, env_var in DEMO_ACCOUNTS:
            if role not in ROLE_PERMISSIONS:
                raise SeedError(f"Role {role.value!r} is missing from ROLE_PERMISSIONS")
            env_val = get_clean_env(env_var)
            if env_val:
                resolved.append((username, role, env_val, f"env:{env_var}", None))
            elif generate_passwords:
                gen = secrets.token_urlsafe(12)
                resolved.append((username, role, gen, f"generated (set {env_var} to pin)", gen))
            else:
                missing_vars.append(env_var)

        if missing_vars:
            raise SeedError(
                "Missing required demo password environment variable(s): "
                + ", ".join(missing_vars)
                + ". Copy .env.example to .env and set them, or pass --generate-passwords."
            )

        results: list[dict[str, str]] = []
        for username, role, plain_pw, source, printed_pw in resolved:
            existing = auth_db.get_user_by_username(username)
            if existing:
                if reset_passwords:
                    auth_db.update_user(existing["id"], role=role.value, is_active=1)
                    auth_db.update_user_password(existing["id"], hash_password(plain_pw))
                    status = "reset"
                else:
                    status = "exists"
            else:
                auth_db.create_user(username, hash_password(plain_pw), role.value)
                status = "created"

            entry: dict[str, str] = {
                "username": username,
                "role": role.value,
                "status": status,
                "source": source,
            }
            if printed_pw is not None and status in ("created", "reset"):
                entry["generated_password"] = printed_pw
            results.append(entry)

        return results
    finally:
        if db_path is not None:
            auth_db.AUTH_DB_PATH = orig_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=f"Seed demo RBAC users for {settings.APP_NAME}")
    parser.add_argument(
        "--reset-passwords",
        action="store_true",
        help="Update passwords and active roles of existing demo users",
    )
    parser.add_argument(
        "--generate-passwords",
        action="store_true",
        help="Generate random passwords when DEMO_*_PASSWORD env vars are not set (printed once)",
    )
    parser.add_argument(
        "--strict-db",
        action="store_true",
        help="Fail loudly if auth DB file or users table does not already exist",
    )
    args = parser.parse_args(argv)

    try:
        results = seed_demo_users(
            reset_passwords=args.reset_passwords,
            generate_passwords=args.generate_passwords,
            create_if_missing=not args.strict_db,
        )
    except SeedError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    dialect = auth_db.get_auth_dialect()
    db_desc = f"sqlite ({auth_db.AUTH_DB_PATH.resolve()})" if dialect == "sqlite" else dialect
    print("=" * 72)
    print(f"  {settings.APP_NAME} — Demo User Seeding Summary")
    print(f"  Database: {db_desc}")
    print("=" * 72)
    for row in results:
        pw_note = (
            f"  generated_password={row['generated_password']}"
            if "generated_password" in row
            else ""
        )
        print(
            f"  [{row['status']:7s}] {row['username']:12s} "
            f"role={row['role']:17s} source={row['source']}{pw_note}"
        )
    print("=" * 72)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
