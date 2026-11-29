"""
tests/test_google_auth.py — Backend verification, RBAC, and approval lifecycle
tests for POST /api/auth/google.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.app.auth.permissions import Role
from backend.app.auth.security import (
    create_access_token,
    hash_password,
    reset_all_rate_limits,
)


@pytest.fixture()
def google_env(tmp_path):
    import backend.app.api.appointments as apt_mod
    import backend.app.auth.database as auth_db
    from backend.main import app

    orig_auth = auth_db.AUTH_DB_PATH
    orig_apt = apt_mod.DB_PATH
    auth_db.AUTH_DB_PATH = tmp_path / "auth.db"
    apt_mod.DB_PATH = tmp_path / "appointments.db"
    reset_all_rate_limits()

    with TestClient(app) as client:
        admin = auth_db.create_user(
            "g_admin",
            hash_password("AdminStrong#2026"),
            Role.ADMIN.value,
            full_name="Admin User",
            email="admin@slotwise.org",
        )
        coord = auth_db.create_user(
            "g_coord",
            hash_password("CoordStrong#2026"),
            Role.CARE_COORDINATOR.value,
            full_name="Coord User",
            email="coord@slotwise.org",
        )
        yield {
            "client": client,
            "auth_db": auth_db,
            "admin": admin,
            "admin_token": create_access_token(admin["id"], admin["username"], Role.ADMIN.value),
            "coord": coord,
        }

    reset_all_rate_limits()
    auth_db.AUTH_DB_PATH = orig_auth
    apt_mod.DB_PATH = orig_apt


def test_google_auth_returns_503_when_client_id_not_configured(google_env, monkeypatch):
    monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)
    client: TestClient = google_env["client"]
    resp = client.post("/api/auth/google", json={"credential": "header.payload.signature"})
    assert resp.status_code == 503
    assert "not configured" in resp.json()["detail"].lower()


def test_google_auth_rejects_invalid_and_unverified_tokens(google_env, monkeypatch):
    import backend.app.api.auth as auth_api

    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client-id.apps.googleusercontent.com")
    client: TestClient = google_env["client"]
    auth_db = google_env["auth_db"]

    def _raise_bad(*_args, **_kwargs):
        raise ValueError("Invalid Google credential")

    monkeypatch.setattr(auth_api, "verify_google_id_token", _raise_bad)
    bad_resp = client.post("/api/auth/google", json={"credential": "tampered.jwt.token"})
    assert bad_resp.status_code == 401
    assert bad_resp.json()["detail"] == "Invalid Google credential"

    # Never log the raw credential token in audit log
    entries = auth_db.list_audit_entries(limit=20)["entries"]
    assert all("tampered.jwt.token" not in str(e) for e in entries)

    monkeypatch.setattr(
        auth_api,
        "verify_google_id_token",
        lambda *_a, **_kw: {"email": "unverified@clinic.org", "email_verified": False},
    )
    unverified_resp = client.post("/api/auth/google", json={"credential": "valid.format.token"})
    assert unverified_resp.status_code == 403


def test_google_auth_logs_in_active_user_with_db_role_and_blocks_inactive(google_env, monkeypatch):
    import backend.app.api.auth as auth_api

    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client-id.apps.googleusercontent.com")
    client: TestClient = google_env["client"]
    auth_db = google_env["auth_db"]

    monkeypatch.setattr(
        auth_api,
        "verify_google_id_token",
        lambda *_a, **_kw: {"email": "COORD@slotwise.org", "email_verified": True, "name": "Coord User"},
    )
    resp = client.post("/api/auth/google", json={"credential": "valid.google.id.token", "remember_me": True})
    assert resp.status_code == 200
    body = resp.json()
    assert body["user"]["username"] == "g_coord"
    assert body["user"]["role"] == Role.CARE_COORDINATOR.value
    assert body["access_token"]

    # Suspend user -> Google login now blocked cleanly
    auth_db.set_user_status(google_env["coord"]["id"], "suspended")
    susp_resp = client.post("/api/auth/google", json={"credential": "valid.google.id.token"})
    assert susp_resp.status_code == 403
    assert susp_resp.json()["detail"] == "Account is deactivated"


def test_google_auth_unregistered_email_creates_pending_until_admin_approves(google_env, monkeypatch):
    import backend.app.api.auth as auth_api

    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client-id.apps.googleusercontent.com")
    client: TestClient = google_env["client"]
    auth_db = google_env["auth_db"]

    monkeypatch.setattr(
        auth_api,
        "verify_google_id_token",
        lambda *_a, **_kw: {"email": "new.doctor@clinic.org", "email_verified": True, "name": "Dr. New Doctor"},
    )

    first = client.post("/api/auth/google", json={"credential": "valid.google.id.token"})
    assert first.status_code == 202
    assert first.json()["status"] == "pending"
    assert "access_token" not in first.json()

    created = auth_db.get_user_by_email("new.doctor@clinic.org")
    assert created is not None
    assert created["status"] == "pending"
    assert created["role"] == ""
    assert created["is_active"] == 0

    # Repeating while still pending stays blocked with 403 generic awaiting-approval message
    second = client.post("/api/auth/google", json={"credential": "valid.google.id.token"})
    assert second.status_code == 403
    assert second.json()["detail"] == "Your account is awaiting admin approval."

    # Admin approves as clinician
    admin_headers = {"Authorization": f"Bearer {google_env['admin_token']}"}
    approve_resp = client.post(
        f"/api/admin/signups/{created['id']}/approve",
        headers=admin_headers,
        json={"role": Role.CLINICIAN.value},
    )
    assert approve_resp.status_code == 200

    # Now Google sign-in succeeds with clinician role from DB
    third = client.post("/api/auth/google", json={"credential": "valid.google.id.token"})
    assert third.status_code == 200
    assert third.json()["user"]["role"] == Role.CLINICIAN.value
