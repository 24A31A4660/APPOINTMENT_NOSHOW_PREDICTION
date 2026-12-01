"""
tests/test_auth_logging.py — Regression tests for safe server-side auth rejection
and bootstrap logging (without leaking passwords, tokens, or password hashes).
"""
from __future__ import annotations

import logging
import os

import jwt
import pytest
from fastapi.testclient import TestClient
from google.auth import exceptions as google_exceptions

from backend.app.auth.permissions import Role
from backend.app.auth.security import (
    GoogleTokenVerificationError,
    hash_password,
    reset_all_rate_limits,
    verify_google_id_token,
)


def test_verify_google_id_token_classifies_audience_expiry_issuer_without_leaking_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import backend.app.auth.security as sec

    expected_cid = "expected-client-123456.apps.googleusercontent.com"
    wrong_cid = "wrong-client-999999.apps.googleusercontent.com"
    token = jwt.encode(
        {"aud": wrong_cid, "iss": "https://accounts.google.com", "sub": "abc"},
        "secret-for-test-token-payload-only",
        algorithm="HS256",
    )

    def _raise_google_aud(*_a, **_kw):
        raise google_exceptions.InvalidValue(f"Token has wrong audience {wrong_cid}, expected {expected_cid}")

    monkeypatch.setattr(sec.google_id_token, "verify_oauth2_token", _raise_google_aud)
    with pytest.raises(GoogleTokenVerificationError) as exc_info:
        verify_google_id_token(token, expected_cid)
    assert "google_audience_mismatch" in exc_info.value.reason
    assert str(exc_info.value) == "Invalid Google credential"
    assert token not in exc_info.value.reason

    def _raise_pyjwt_aud(*_a, **_kw):
        raise jwt.InvalidAudienceError("Audience doesn't match")

    monkeypatch.setattr(sec.google_id_token, "verify_oauth2_token", _raise_pyjwt_aud)
    with pytest.raises(GoogleTokenVerificationError) as pyjwt_exc:
        verify_google_id_token(token, expected_cid)
    assert "google_audience_mismatch" in pyjwt_exc.value.reason
    assert token not in pyjwt_exc.value.reason

    monkeypatch.setattr(
        sec.google_id_token,
        "verify_oauth2_token",
        lambda *_a, **_kw: (_ for _ in ()).throw(jwt.ExpiredSignatureError("Signature has expired")),
    )
    with pytest.raises(GoogleTokenVerificationError) as exp_exc:
        verify_google_id_token(token, expected_cid)
    assert exp_exc.value.reason == "google_token_expired"

    monkeypatch.setattr(
        sec.google_id_token,
        "verify_oauth2_token",
        lambda *_a, **_kw: {"aud": expected_cid, "iss": "https://evil.example.com", "email": "x@y.com"},
    )
    with pytest.raises(GoogleTokenVerificationError) as iss_exc:
        verify_google_id_token(token, expected_cid)
    assert iss_exc.value.reason == "google_issuer_mismatch"


def test_auth_rejection_logs_reasons_safely_with_generic_browser_responses(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    import backend.app.api.appointments as apt_mod
    import backend.app.api.auth as auth_api
    import backend.app.auth.database as auth_db
    from backend.main import app

    orig_auth = auth_db.AUTH_DB_PATH
    orig_apt = apt_mod.DB_PATH
    auth_db.AUTH_DB_PATH = tmp_path / "auth.db"
    apt_mod.DB_PATH = tmp_path / "appointments.db"
    reset_all_rate_limits()

    try:
        caplog.set_level(logging.INFO)
        with TestClient(app) as client:
            secret_pw = "CorrectAdminPass!2026"
            wrong_pw = "WrongSubmittedSecret!999"
            active_user = auth_db.create_user(
                "active_admin",
                hash_password(secret_pw),
                Role.ADMIN.value,
                email="active@slotwise.org",
            )
            auth_db.create_pending_signup(
                username="pending_doc",
                email="pending@slotwise.org",
                full_name="Pending Doc",
                password_hash=hash_password(secret_pw),
                requested_role=Role.CLINICIAN.value,
            )
            auth_db.create_user(
                "suspended_doc",
                hash_password(secret_pw),
                Role.CLINICIAN.value,
                email="suspended@slotwise.org",
                status="suspended",
                is_active=0,
            )

            all_logs: list[str] = []

            # 1. User not found
            caplog.clear()
            r1 = client.post("/api/auth/login", json={"username": "missing_user", "password": wrong_pw})
            assert r1.status_code == 401
            assert r1.json()["detail"] == "Invalid username or password"
            assert any("reason=user_not_found" in rec.message for rec in caplog.records)
            all_logs.extend(rec.message for rec in caplog.records)

            # 2. Wrong password (must never log submitted password or hash)
            caplog.clear()
            r2 = client.post("/api/auth/login", json={"username": active_user["username"], "password": wrong_pw})
            assert r2.status_code == 401
            assert r2.json()["detail"] == "Invalid username or password"
            assert any("reason=wrong_password" in rec.message for rec in caplog.records)
            all_logs.extend(rec.message for rec in caplog.records)

            # 3. Pending & inactive users
            caplog.clear()
            r3 = client.post("/api/auth/login", json={"username": "pending_doc", "password": secret_pw})
            assert r3.status_code == 403
            assert any("reason=pending_user" in rec.message for rec in caplog.records)
            all_logs.extend(rec.message for rec in caplog.records)

            caplog.clear()
            r4 = client.post("/api/auth/login", json={"username": "suspended_doc", "password": secret_pw})
            assert r4.status_code == 403
            assert any("reason=inactive_user" in rec.message for rec in caplog.records)
            all_logs.extend(rec.message for rec in caplog.records)

            # 4. Demo login disabled
            caplog.clear()
            monkeypatch.delenv("ENABLE_DEMO_QUICK_LOGIN", raising=False)
            r5 = client.post("/api/auth/demo-login", json={"username": "admin"})
            assert r5.status_code == 403
            assert r5.json()["detail"] == "Demo quick login is disabled"
            assert any("reason=demo_login_disabled" in rec.message for rec in caplog.records)
            all_logs.extend(rec.message for rec in caplog.records)

            # 5. Google audience mismatch (must never log raw credential)
            caplog.clear()
            monkeypatch.setenv("GOOGLE_CLIENT_ID", "expected-client-123456.apps.googleusercontent.com")
            bad_tok = "fake-google-id-token-should-never-be-logged"
            monkeypatch.setattr(
                auth_api,
                "verify_google_id_token",
                lambda *_a, **_kw: (_ for _ in ()).throw(
                    GoogleTokenVerificationError(
                        "google_audience_mismatch (expected_aud=expected-cli...tent.com, token_aud=wrong...)"
                    )
                ),
            )
            r6 = client.post("/api/auth/google", json={"credential": bad_tok})
            assert r6.status_code == 401
            assert r6.json()["detail"] == "Invalid Google credential"
            assert any("reason=google_audience_mismatch" in rec.message for rec in caplog.records)
            assert all(bad_tok not in rec.message for rec in caplog.records)
            all_logs.extend(rec.message for rec in caplog.records)

            # 6. Google email not registered
            caplog.clear()
            monkeypatch.setattr(
                auth_api,
                "verify_google_id_token",
                lambda *_a, **_kw: {
                    "email": "brandnew.nurse@hospital.org",
                    "email_verified": True,
                    "name": "Brand New",
                },
            )
            r7 = client.post("/api/auth/google", json={"credential": bad_tok})
            assert r7.status_code == 202
            assert r7.json()["message"] == "Your account is awaiting admin approval."
            assert any("reason=email_not_registered" in rec.message for rec in caplog.records)
            all_logs.extend(rec.message for rec in caplog.records)

            joined_logs = "\n".join(all_logs)
            assert secret_pw not in joined_logs
            assert wrong_pw not in joined_logs
            assert bad_tok not in joined_logs
            assert "$2b$" not in joined_logs and "$2a$" not in joined_logs
    finally:
        reset_all_rate_limits()
        auth_db.AUTH_DB_PATH = orig_auth
        apt_mod.DB_PATH = orig_apt


def test_bootstrap_admin_empty_db_and_logs_role_status_counts(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    import backend.app.api.appointments as apt_mod
    import backend.app.auth.database as auth_db
    from backend.main import app

    orig_auth = auth_db.AUTH_DB_PATH
    orig_apt = apt_mod.DB_PATH
    auth_db.AUTH_DB_PATH = tmp_path / "boot_empty_auth.db"
    apt_mod.DB_PATH = tmp_path / "boot_empty_apt.db"
    reset_all_rate_limits()
    strong_pw = "BootstrapEmptyStrong#2026"

    try:
        caplog.set_level(logging.INFO)
        monkeypatch.setenv("ADMIN_BOOTSTRAP_USERNAME", "boot_admin")
        monkeypatch.setenv("ADMIN_BOOTSTRAP_PASSWORD", strong_pw)
        monkeypatch.setenv("ADMIN_BOOTSTRAP_EMAIL", "boot.admin@clinic.org")
        monkeypatch.delenv("ADMIN_BOOTSTRAP_FULL_NAME", raising=False)

        with TestClient(app) as client:
            resp = client.post(
                "/api/auth/login",
                json={"username": "boot_admin", "password": strong_pw},
            )
            assert resp.status_code == 200
            assert resp.json()["user"]["role"] == Role.ADMIN.value

        msgs = [rec.message for rec in caplog.records]
        assert any("Admin bootstrap completed via startup env vars (active_admins=1, user_count=1)" in m for m in msgs)
        assert any(
            "Auth DB ready (" in m
            and "by_role={'admin': 1}" in m
            and "by_status={'active': 1}" in m
            for m in msgs
        )
        all_text = "\n".join(msgs)
        assert strong_pw not in all_text
        assert "$2b$" not in all_text and "$2a$" not in all_text
    finally:
        reset_all_rate_limits()
        auth_db.AUTH_DB_PATH = orig_auth
        apt_mod.DB_PATH = orig_apt


def test_bootstrap_admin_promotes_pending_user_with_same_email(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    import backend.app.api.appointments as apt_mod
    import backend.app.api.auth as auth_api
    import backend.app.auth.database as auth_db
    from backend.main import app

    orig_auth = auth_db.AUTH_DB_PATH
    orig_apt = apt_mod.DB_PATH
    auth_db.AUTH_DB_PATH = tmp_path / "boot_promote_auth.db"
    apt_mod.DB_PATH = tmp_path / "boot_promote_apt.db"
    reset_all_rate_limits()
    strong_pw = "PromotedGoogleAdmin#2026"

    try:
        auth_db.init_auth_tables()
        pending = auth_db.create_pending_signup(
            username="pending_google_user",
            email="pending.boss@clinic.org",
            full_name="Dr. Pending Boss",
            password_hash=hash_password("UnusableRandomGoogleSecret#999"),
            requested_role=Role.VIEWER.value,
        )
        assert auth_db.count_active_admins() == 0

        caplog.set_level(logging.INFO)
        monkeypatch.setenv("ADMIN_BOOTSTRAP_USERNAME", "admin")
        monkeypatch.setenv("ADMIN_BOOTSTRAP_EMAIL", "PENDING.BOSS@clinic.org")
        monkeypatch.setenv("ADMIN_BOOTSTRAP_PASSWORD", strong_pw)
        monkeypatch.setenv("GOOGLE_CLIENT_ID", "expected-client-123456.apps.googleusercontent.com")
        monkeypatch.setattr(
            auth_api,
            "verify_google_id_token",
            lambda *_a, **_kw: {
                "email": "pending.boss@clinic.org",
                "email_verified": True,
                "name": "Dr. Pending Boss",
            },
        )

        with TestClient(app) as client:
            assert auth_db.count_users() == 1
            assert auth_db.count_active_admins() == 1
            promoted = auth_db.get_user_by_id(pending["id"])
            assert promoted is not None
            assert promoted["role"] == Role.ADMIN.value
            assert promoted["status"] == "active"
            assert promoted["is_active"] == 1

            pw_login = client.post(
                "/api/auth/login",
                json={"username": "pending_google_user", "password": strong_pw},
            )
            assert pw_login.status_code == 200
            assert pw_login.json()["user"]["role"] == Role.ADMIN.value

            g_login = client.post("/api/auth/google", json={"credential": "valid.google.id.token"})
            assert g_login.status_code == 200
            assert g_login.json()["user"]["role"] == Role.ADMIN.value

        msgs = [rec.message for rec in caplog.records]
        assert any("Promoted existing user 'pending_google_user'" in m for m in msgs)
        assert any("by_role={'admin': 1}" in m and "by_status={'active': 1}" in m for m in msgs)
        assert all(strong_pw not in m for m in msgs)
    finally:
        reset_all_rate_limits()
        auth_db.AUTH_DB_PATH = orig_auth
        apt_mod.DB_PATH = orig_apt


def test_bootstrap_admin_skips_when_active_admin_exists(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    import backend.app.api.appointments as apt_mod
    import backend.app.auth.database as auth_db
    from backend.main import app

    orig_auth = auth_db.AUTH_DB_PATH
    orig_apt = apt_mod.DB_PATH
    auth_db.AUTH_DB_PATH = tmp_path / "boot_skip_auth.db"
    apt_mod.DB_PATH = tmp_path / "boot_skip_apt.db"
    reset_all_rate_limits()
    existing_pw = "ExistingActiveAdmin#2026"
    attempted_pw = "ShouldNeverBeApplied#2026"

    try:
        auth_db.init_auth_tables()
        auth_db.create_user(
            "existing_admin",
            hash_password(existing_pw),
            Role.ADMIN.value,
            email="existing.admin@clinic.org",
        )
        auth_db.create_pending_signup(
            username="pending_viewer",
            email="pending.viewer@clinic.org",
            full_name="Pending Viewer",
            password_hash=hash_password("ViewerPass#2026"),
            requested_role=Role.VIEWER.value,
        )

        caplog.set_level(logging.INFO)
        monkeypatch.setenv("ADMIN_BOOTSTRAP_USERNAME", "existing_admin")
        monkeypatch.setenv("ADMIN_BOOTSTRAP_EMAIL", "existing.admin@clinic.org")
        monkeypatch.setenv("ADMIN_BOOTSTRAP_PASSWORD", attempted_pw)

        with TestClient(app) as client:
            assert auth_db.count_users() == 2
            assert auth_db.count_active_admins() == 1
            # Existing admin keeps original password; bootstrap password is not applied
            assert client.post(
                "/api/auth/login",
                json={"username": "existing_admin", "password": existing_pw},
            ).status_code == 200
            assert client.post(
                "/api/auth/login",
                json={"username": "existing_admin", "password": attempted_pw},
            ).status_code == 401

        msgs = [rec.message for rec in caplog.records]
        assert any("Admin bootstrap skipped: active admin already exists (active_admins=1)" in m for m in msgs)
        assert any("by_role=" in m and "by_status=" in m for m in msgs)
        assert all(existing_pw not in m and attempted_pw not in m for m in msgs)
    finally:
        reset_all_rate_limits()
        auth_db.AUTH_DB_PATH = orig_auth
        apt_mod.DB_PATH = orig_apt


def test_bootstrap_admin_rejects_weak_password_without_logging_it(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    import backend.app.api.appointments as apt_mod
    import backend.app.auth.database as auth_db
    from backend.main import app

    orig_auth = auth_db.AUTH_DB_PATH
    orig_apt = apt_mod.DB_PATH
    auth_db.AUTH_DB_PATH = tmp_path / "boot_weak_auth.db"
    apt_mod.DB_PATH = tmp_path / "boot_weak_apt.db"
    weak_pw = "weakpass"

    try:
        caplog.set_level(logging.INFO)
        monkeypatch.setenv("ADMIN_BOOTSTRAP_USERNAME", "boot_admin")
        monkeypatch.setenv("ADMIN_BOOTSTRAP_PASSWORD", weak_pw)
        monkeypatch.delenv("ADMIN_BOOTSTRAP_EMAIL", raising=False)

        with TestClient(app):
            assert auth_db.count_users() == 0
            assert auth_db.count_active_admins() == 0

        msgs = [rec.message for rec in caplog.records]
        assert any("Admin bootstrap failed" in m for m in msgs)
        assert not any("Admin bootstrap completed" in m for m in msgs)
        assert any("user_count=0, active_admins=0" in m for m in msgs)
        assert all(weak_pw not in m for m in msgs)
        assert os.environ.get("ADMIN_BOOTSTRAP_USERNAME") == "boot_admin"
    finally:
        auth_db.AUTH_DB_PATH = orig_auth
        apt_mod.DB_PATH = orig_apt
