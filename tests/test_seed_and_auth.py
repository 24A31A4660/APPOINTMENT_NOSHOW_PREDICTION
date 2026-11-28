"""
tests/test_seed_and_auth.py — Regression tests for .env loading, password hashing,
idempotent demo seeding, login across all six roles, 401/429 handling, and rate-limit resets.
"""
from __future__ import annotations

import logging
import os
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.auth import database as auth_db
from backend.app.auth.permissions import ROLE_PERMISSIONS
from backend.app.auth.security import (
    RATE_LIMIT_MAX,
    _login_attempts,
    hash_password,
    verify_password,
)
from backend.app.core.env import load_project_env, strip_env_value
from backend.main import app
from scripts import seed_demo_users as seeder

TEST_DEMO_PASSWORDS: dict[str, str] = {
    "DEMO_ADMIN_PASSWORD": "Test-Admin-Pass!901",
    "DEMO_CLINICIAN_PASSWORD": "Test-Clinician-Pass!902",
    "DEMO_COORDINATOR_PASSWORD": "Test-Coordinator-Pass!903",
    "DEMO_FRONTDESK_PASSWORD": "Test-Frontdesk-Pass!904",
    "DEMO_ANALYST_PASSWORD": "Test-Analyst-Pass!905",
    "DEMO_VIEWER_PASSWORD": "Test-Viewer-Pass!906",
}


def _apply_demo_env(monkeypatch: pytest.MonkeyPatch, suffix: str = "") -> None:
    for var, val in TEST_DEMO_PASSWORDS.items():
        monkeypatch.setenv(var, f"{val}{suffix}")


def test_password_hash_and_verify_roundtrip() -> None:
    plain = "Roundtrip-Check!2026"
    hashed = hash_password(plain)
    assert hashed != plain
    assert hashed.startswith("$2")
    assert verify_password(plain, hashed) is True
    assert verify_password("Wrong-Password!2026", hashed) is False


def test_env_loader_strips_quotes_and_whitespace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        'DEMO_ADMIN_PASSWORD="  QuotedPass!1  "\n'
        "DEMO_VIEWER_PASSWORD='SingleQuoted!2'   \n"
        "PLAIN_VAL =   bare_value   \n",
        encoding="utf-8",
    )
    monkeypatch.delenv("DEMO_ADMIN_PASSWORD", raising=False)
    monkeypatch.delenv("DEMO_VIEWER_PASSWORD", raising=False)
    monkeypatch.delenv("PLAIN_VAL", raising=False)

    result_path = load_project_env(env_path=env_file, override=True)
    assert result_path == env_file
    assert os.environ["DEMO_ADMIN_PASSWORD"] == "QuotedPass!1"
    assert os.environ["DEMO_VIEWER_PASSWORD"] == "SingleQuoted!2"
    assert os.environ["PLAIN_VAL"] == "bare_value"
    assert strip_env_value(' "abc"  ') == "abc"


def test_seed_fails_loudly_when_env_vars_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for var in TEST_DEMO_PASSWORDS:
        monkeypatch.delenv(var, raising=False)
    # Prevent reading developer's local .env file if one exists
    monkeypatch.setattr(seeder, "load_project_env", lambda: {})

    with pytest.raises(seeder.SeedError, match="Missing required demo password"):
        seeder.seed_demo_users(db_path=tmp_path / "missing_env.db")


def test_seed_fails_loudly_on_missing_db_or_table(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _apply_demo_env(monkeypatch)
    monkeypatch.setattr(seeder, "load_project_env", lambda: {})

    nonexistent = tmp_path / "does_not_exist.db"
    with pytest.raises(seeder.SeedError, match="not found"):
        seeder.seed_demo_users(create_if_missing=False, db_path=nonexistent)

    empty_db = tmp_path / "empty.db"
    conn = sqlite3.connect(str(empty_db))
    conn.close()
    with pytest.raises(seeder.SeedError, match="users"):
        seeder.seed_demo_users(create_if_missing=False, db_path=empty_db)


def test_seed_idempotent_and_reset_passwords(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "seed_test.db"
    monkeypatch.setattr(seeder, "load_project_env", lambda: {})
    _apply_demo_env(monkeypatch)

    first = seeder.seed_demo_users(db_path=db_file)
    assert len(first) == 6
    assert all(item["status"] == "created" for item in first)

    second = seeder.seed_demo_users(db_path=db_file)
    assert len(second) == 6
    assert all(item["status"] == "exists" for item in second)

    # Confirm no duplicates in DB and every seeded role matches ROLE_PERMISSIONS
    orig_path = auth_db.AUTH_DB_PATH
    auth_db.AUTH_DB_PATH = db_file
    try:
        assert auth_db.count_users() == 6
        rows = auth_db.list_users()
        assert len(rows) == 6
        for row in rows:
            assert row["is_active"] == 1
            assert any(r.value == row["role"] for r in ROLE_PERMISSIONS)

        # Rotate passwords via --reset-passwords
        _apply_demo_env(monkeypatch, suffix="-Rotated")
        rotated = seeder.seed_demo_users(reset_passwords=True, db_path=db_file)
        assert all(item["status"] == "reset" for item in rotated)
        assert auth_db.count_users() == 6

        admin_row = auth_db.get_user_by_username("admin")
        assert admin_row is not None
        assert verify_password(TEST_DEMO_PASSWORDS["DEMO_ADMIN_PASSWORD"] + "-Rotated", admin_row["password_hash"])
    finally:
        auth_db.AUTH_DB_PATH = orig_path


def test_seed_then_login_all_roles_me_401_429_and_reset(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    db_file = tmp_path / "live_auth.db"
    orig_path = auth_db.AUTH_DB_PATH
    auth_db.AUTH_DB_PATH = db_file
    _login_attempts.clear()

    try:
        # Startup with 0 users logs a clear warning
        caplog.set_level(logging.WARNING, logger="backend.main")
        with TestClient(app):
            assert any("has 0 users" in rec.message for rec in caplog.records)

        # Now seed cleanly via script helper
        monkeypatch.setattr(seeder, "load_project_env", lambda: {})
        _apply_demo_env(monkeypatch)
        seeded = seeder.seed_demo_users(db_path=db_file)
        assert len(seeded) == 6

        with TestClient(app) as client:
            tokens_by_user: dict[str, str] = {}
            for username, expected_role, env_var in seeder.DEMO_ACCOUNTS:
                resp = client.post(
                    "/api/auth/login",
                    json={"username": username, "password": TEST_DEMO_PASSWORDS[env_var]},
                )
                assert resp.status_code == 200, f"{username} login failed: {resp.text}"
                body = resp.json()
                assert body["user"]["role"] == expected_role.value
                tokens_by_user[username] = body["access_token"]

                me = client.get(
                    "/api/auth/me",
                    headers={"Authorization": f"Bearer {body['access_token']}"},
                )
                assert me.status_code == 200
                assert me.json()["username"] == username
                assert me.json()["role"] == expected_role.value

            # Wrong password returns generic 401
            bad_pw = client.post(
                "/api/auth/login",
                json={"username": "admin", "password": "DefinitelyWrongPassword!"},
            )
            assert bad_pw.status_code == 401
            assert bad_pw.json()["detail"] == "Invalid username or password"

            # Unknown username returns identical generic 401
            bad_user = client.post(
                "/api/auth/login",
                json={"username": "nobody", "password": "DefinitelyWrongPassword!"},
            )
            assert bad_user.status_code == 401
            assert bad_user.json()["detail"] == "Invalid username or password"

            # Trigger lockout (> RATE_LIMIT_MAX attempts from same client IP)
            for _ in range(RATE_LIMIT_MAX):
                client.post(
                    "/api/auth/login",
                    json={"username": "viewer", "password": "bad"},
                )
            locked = client.post(
                "/api/auth/login",
                json={
                    "username": "viewer",
                    "password": TEST_DEMO_PASSWORDS["DEMO_VIEWER_PASSWORD"],
                },
            )
            assert locked.status_code == 429

            # Non-admin cannot reset rate limits
            denied = client.post(
                "/api/auth/rate-limits/reset",
                headers={"Authorization": f"Bearer {tokens_by_user['viewer']}"},
            )
            assert denied.status_code == 403

            # Admin resets rate limits -> viewer login succeeds immediately
            reset_ok = client.post(
                "/api/auth/rate-limits/reset",
                headers={"Authorization": f"Bearer {tokens_by_user['admin']}"},
            )
            assert reset_ok.status_code == 200
            assert reset_ok.json()["cleared"] >= 1

            recovered = client.post(
                "/api/auth/login",
                json={
                    "username": "viewer",
                    "password": TEST_DEMO_PASSWORDS["DEMO_VIEWER_PASSWORD"],
                },
            )
            assert recovered.status_code == 200
            assert recovered.json()["user"]["role"] == "viewer"

            # Demo quick-login is disabled by default (403)
            monkeypatch.delenv("ENABLE_DEMO_QUICK_LOGIN", raising=False)
            quick_disabled = client.post("/api/auth/demo-login", json={"username": "admin"})
            assert quick_disabled.status_code == 403

            # When enabled in local env, one-click login works for all 6 seeded roles
            monkeypatch.setenv("ENABLE_DEMO_QUICK_LOGIN", "true")
            for username, expected_role, _env_var in seeder.DEMO_ACCOUNTS:
                quick_ok = client.post("/api/auth/demo-login", json={"username": username})
                assert quick_ok.status_code == 200, f"quick login failed for {username}: {quick_ok.text}"
                assert quick_ok.json()["user"]["role"] == expected_role.value
    finally:
        auth_db.AUTH_DB_PATH = orig_path
        _login_attempts.clear()
