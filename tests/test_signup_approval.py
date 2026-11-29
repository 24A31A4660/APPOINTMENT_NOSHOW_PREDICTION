"""
tests/test_signup_approval.py — Comprehensive security, migration, RBAC, and
lifecycle tests for self-signup with mandatory admin approval.
"""
from __future__ import annotations

import sqlite3

import pytest
from fastapi.testclient import TestClient

from backend.app.auth.permissions import ROLE_PERMISSIONS, Permission, Role
from backend.app.auth.security import (
    SIGNUP_EMAIL_RATE_LIMIT_MAX,
    create_access_token,
    hash_password,
    reset_all_rate_limits,
)


@pytest.fixture()
def signup_env(tmp_path):
    import backend.app.api.appointments as apt_mod
    import backend.app.auth.database as auth_db
    from backend.main import app

    orig_auth = auth_db.AUTH_DB_PATH
    orig_apt = apt_mod.DB_PATH
    auth_db.AUTH_DB_PATH = tmp_path / "auth.db"
    apt_mod.DB_PATH = tmp_path / "appointments.db"
    reset_all_rate_limits()

    with TestClient(app) as client:
        tokens: dict[Role, str] = {}
        users: dict[Role, dict] = {}
        for role in Role:
            u = auth_db.create_user(
                f"seeded_{role.value}",
                hash_password("SeededStrong!123"),
                role.value,
                full_name=f"Seeded {role.value}",
                email=f"{role.value}@slotwise.org",
            )
            users[role] = u
            tokens[role] = create_access_token(u["id"], u["username"], role.value)

        yield {
            "client": client,
            "auth_db": auth_db,
            "tokens": tokens,
            "users": users,
            "db_path": auth_db.AUTH_DB_PATH,
        }

    reset_all_rate_limits()
    auth_db.AUTH_DB_PATH = orig_auth
    apt_mod.DB_PATH = orig_apt


def _signup_payload(**overrides) -> dict:
    base = {
        "full_name": "Dr. Priya Nair",
        "email": "priya.nair@clinic.org",
        "username": "priya_nair",
        "password": "ClinicStrong#2026",
        "requested_role": "clinician",
        "website": "",
    }
    base.update(overrides)
    return base


def test_legacy_db_migration_is_idempotent_and_preserves_existing_users(tmp_path):
    import backend.app.auth.database as auth_db
    from backend.main import app

    legacy_db = tmp_path / "legacy_auth.db"
    conn = sqlite3.connect(str(legacy_db))
    conn.executescript(
        """
        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL,
            is_active INTEGER DEFAULT 1,
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE audit_log (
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
        """
    )
    conn.execute(
        "INSERT INTO users (username, password_hash, role, is_active) VALUES (?,?,?,?)",
        ("legacy_admin", hash_password("LegacyPass!999"), "admin", 1),
    )
    conn.execute(
        "INSERT INTO users (username, password_hash, role, is_active) VALUES (?,?,?,?)",
        ("legacy_disabled", hash_password("LegacyPass!999"), "viewer", 0),
    )
    conn.commit()
    conn.close()

    orig = auth_db.AUTH_DB_PATH
    auth_db.AUTH_DB_PATH = legacy_db
    try:
        auth_db.init_auth_tables()
        auth_db.init_auth_tables()  # Must be safely idempotent

        active_row = auth_db.get_user_by_username("legacy_admin")
        disabled_row = auth_db.get_user_by_username("legacy_disabled")
        assert active_row is not None and active_row["status"] == "active"
        assert disabled_row is not None and disabled_row["status"] == "suspended"

        with TestClient(app) as client:
            resp = client.post(
                "/api/auth/login",
                json={"username": "legacy_admin", "password": "LegacyPass!999"},
            )
            assert resp.status_code == 200
            assert resp.json()["user"]["role"] == "admin"
    finally:
        auth_db.AUTH_DB_PATH = orig


def test_signup_validation_rejects_weak_passwords_bad_email_and_admin_role(signup_env):
    client: TestClient = signup_env["client"]

    short_pw = client.post("/api/auth/signup", json=_signup_payload(password="Short1!"))
    assert short_pw.status_code == 422

    common_pw = client.post("/api/auth/signup", json=_signup_payload(password="password123"))
    assert common_pw.status_code == 422

    bad_email = client.post("/api/auth/signup", json=_signup_payload(email="not-an-email"))
    assert bad_email.status_code == 422

    admin_req = client.post("/api/auth/signup", json=_signup_payload(requested_role="admin"))
    assert admin_req.status_code == 400


def test_signup_ignores_forged_role_and_status_and_blocks_pending_login(signup_env):
    client: TestClient = signup_env["client"]
    auth_db = signup_env["auth_db"]

    payload = _signup_payload(
        role="admin",
        status="active",
        is_active=True,
    )
    resp = client.post("/api/auth/signup", json=payload)
    assert resp.status_code == 202
    assert resp.json() == {
        "message": "If this email can be registered, your request has been received.",
        "status": "pending",
    }

    row = auth_db.get_user_by_username("priya_nair")
    assert row is not None
    assert row["status"] == "pending"
    assert row["role"] == ""
    assert row["is_active"] == 0
    assert row["requested_role"] == "clinician"

    # Pending user with VALID password receives clear awaiting-approval block and NO token
    login_ok_pw = client.post(
        "/api/auth/login",
        json={"username": "priya_nair", "password": "ClinicStrong#2026"},
    )
    assert login_ok_pw.status_code == 403
    assert login_ok_pw.json()["detail"] == "Your account is awaiting admin approval."
    assert "access_token" not in login_ok_pw.json()

    # Pending user with WRONG password gets generic invalid-credentials 401 (no status leak)
    login_bad_pw = client.post(
        "/api/auth/login",
        json={"username": "priya_nair", "password": "WrongPassword!999"},
    )
    assert login_bad_pw.status_code == 401
    assert login_bad_pw.json()["detail"] == "Invalid username or password"

    # Forged/pre-issued token cannot access protected routes while pending
    forged_token = create_access_token(row["id"], row["username"], "admin")
    me_resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {forged_token}"})
    assert me_resp.status_code == 401


def test_signup_anti_enumeration_and_honeypot(signup_env):
    client: TestClient = signup_env["client"]
    auth_db = signup_env["auth_db"]

    first = client.post("/api/auth/signup", json=_signup_payload())
    dup_username = client.post(
        "/api/auth/signup",
        json=_signup_payload(email="other@clinic.org", username="PRIYA_NAIR"),
    )
    dup_email = client.post(
        "/api/auth/signup",
        json=_signup_payload(email="PRIYA.NAIR@clinic.org", username="priya_other"),
    )
    honeypot = client.post(
        "/api/auth/signup",
        json=_signup_payload(username="bot_user", email="bot@spam.org", website="https://spam.example"),
    )

    expected = {
        "message": "If this email can be registered, your request has been received.",
        "status": "pending",
    }
    assert first.status_code == 202 and first.json() == expected
    assert dup_username.status_code == 202 and dup_username.json() == expected
    assert dup_email.status_code == 202 and dup_email.json() == expected
    assert honeypot.status_code == 202 and honeypot.json() == expected

    assert auth_db.get_user_by_username("bot_user") is None
    assert auth_db.get_user_by_username("priya_other") is None

    actions = {e["action"] for e in auth_db.list_audit_entries(limit=50)["entries"]}
    assert "signup_requested" in actions
    assert "signup_duplicate_ignored" in actions
    assert "signup_honeypot_blocked" in actions


def test_signup_rate_limiting(signup_env):
    client: TestClient = signup_env["client"]
    for i in range(SIGNUP_EMAIL_RATE_LIMIT_MAX):
        r = client.post(
            "/api/auth/signup",
            json=_signup_payload(username=f"ratelimit_u{i}", email="burst@clinic.org"),
        )
        assert r.status_code == 202

    blocked = client.post(
        "/api/auth/signup",
        json=_signup_payload(username="ratelimit_final", email="burst@clinic.org"),
    )
    assert blocked.status_code == 429


@pytest.mark.parametrize(
    "role",
    [r for r in Role if Permission.USERS_APPROVE not in ROLE_PERMISSIONS[r]],
    ids=lambda r: r.value,
)
def test_non_admin_roles_cannot_access_signup_approval_endpoints(signup_env, role: Role):
    client: TestClient = signup_env["client"]
    headers = {"Authorization": f"Bearer {signup_env['tokens'][role]}"}

    assert client.get("/api/admin/signups", headers=headers).status_code == 403
    assert client.post("/api/admin/signups/1/approve", headers=headers, json={"role": "viewer"}).status_code == 403
    assert client.post("/api/admin/signups/1/reject", headers=headers, json={}).status_code == 403
    assert client.post("/api/admin/users/1/suspend", headers=headers).status_code == 403
    assert client.post("/api/admin/users/1/reactivate", headers=headers).status_code == 403


def test_admin_approve_override_role_reject_suspend_and_audit_clean(signup_env):
    client: TestClient = signup_env["client"]
    auth_db = signup_env["auth_db"]
    admin_headers = {"Authorization": f"Bearer {signup_env['tokens'][Role.ADMIN]}"}

    # Unauthenticated request rejected cleanly
    assert client.get("/api/admin/signups").status_code == 401

    # 1. Two applicants register requesting viewer
    assert client.post(
        "/api/auth/signup",
        json=_signup_payload(username="coord_applicant", email="coord.app@clinic.org", requested_role="viewer"),
    ).status_code == 202
    assert client.post(
        "/api/auth/signup",
        json=_signup_payload(username="rejected_applicant", email="rej.app@clinic.org", requested_role="analyst"),
    ).status_code == 202

    pending_resp = client.get("/api/admin/signups?status=pending", headers=admin_headers)
    assert pending_resp.status_code == 200
    assert pending_resp.json()["pending_count"] == 2
    by_name = {u["username"]: u for u in pending_resp.json()["signups"]}
    # Never expose password hashes
    for row in pending_resp.json()["signups"]:
        assert "password_hash" not in row

    coord_id = by_name["coord_applicant"]["id"]
    rej_id = by_name["rejected_applicant"]["id"]

    # 2. Admin approves first applicant with care_coordinator (overriding requested_role=viewer)
    app_resp = client.post(
        f"/api/admin/signups/{coord_id}/approve",
        headers=admin_headers,
        json={"role": Role.CARE_COORDINATOR.value},
    )
    assert app_resp.status_code == 200
    assert app_resp.json()["user"]["status"] == "active"
    assert app_resp.json()["user"]["role"] == Role.CARE_COORDINATOR.value

    # Approved user can log in and receives care_coordinator permissions (not admin)
    login_resp = client.post(
        "/api/auth/login",
        json={"username": "coord_applicant", "password": "ClinicStrong#2026"},
    )
    assert login_resp.status_code == 200
    coord_token = login_resp.json()["access_token"]
    assert login_resp.json()["user"]["role"] == Role.CARE_COORDINATOR.value
    coord_headers = {"Authorization": f"Bearer {coord_token}"}
    assert client.get("/api/appointments", headers=coord_headers).status_code == 200
    assert client.get("/api/admin/signups", headers=coord_headers).status_code == 403

    # 3. Admin rejects second applicant
    rej_resp = client.post(
        f"/api/admin/signups/{rej_id}/reject",
        headers=admin_headers,
        json={"reason": "Unverified clinic email"},
    )
    assert rej_resp.status_code == 200
    assert rej_resp.json()["user"]["status"] == "rejected"

    rej_login = client.post(
        "/api/auth/login",
        json={"username": "rejected_applicant", "password": "ClinicStrong#2026"},
    )
    assert rej_login.status_code == 403
    assert rej_login.json()["detail"] == "Your registration request was not approved."

    # 4. Admin cannot suspend self, can suspend & reactivate coordinator
    admin_id = signup_env["users"][Role.ADMIN]["id"]
    assert client.post(f"/api/admin/users/{admin_id}/suspend", headers=admin_headers).status_code == 400

    susp_resp = client.post(f"/api/admin/users/{coord_id}/suspend", headers=admin_headers)
    assert susp_resp.status_code == 200
    assert susp_resp.json()["user"]["status"] == "suspended"

    assert client.get("/api/appointments", headers=coord_headers).status_code == 401
    susp_login = client.post(
        "/api/auth/login",
        json={"username": "coord_applicant", "password": "ClinicStrong#2026"},
    )
    assert susp_login.status_code == 403

    react_resp = client.post(f"/api/admin/users/{coord_id}/reactivate", headers=admin_headers)
    assert react_resp.status_code == 200
    assert react_resp.json()["user"]["status"] == "active"

    # 5. Verify audit entries contain expected lifecycle events and zero secrets
    entries = auth_db.list_audit_entries(limit=100)["entries"]
    actions = {e["action"] for e in entries}
    assert {
        "signup_requested",
        "signup_approved",
        "signup_rejected",
        "user_suspended",
        "user_reactivated",
    }.issubset(actions)
    for entry in entries:
        serialized = str(entry)
        assert "ClinicStrong#2026" not in serialized
        assert "$2b$" not in serialized
        assert coord_token not in serialized
