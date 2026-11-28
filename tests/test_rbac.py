"""
tests/test_rbac.py — Parameterised RBAC test matrix, token security,
row-level protections, rate limiting, and audit logging tests.
"""
from __future__ import annotations

import io
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient

from backend.app.auth.permissions import (
    ROLE_PERMISSIONS,
    ROUTE_PERMISSION_MAP,
    Permission,
    Role,
)
from backend.app.auth.security import (
    JWT_ALGORITHM,
    JWT_SECRET,
    RATE_LIMIT_MAX,
    _login_attempts,
    create_access_token,
    hash_password,
)


@pytest.fixture(scope="module")
def rbac_env(tmp_path_factory):
    import backend.app.api.appointments as apt_mod
    import backend.app.auth.database as auth_db
    from backend.main import app

    tmp = tmp_path_factory.mktemp("rbac_test")
    orig_auth = auth_db.AUTH_DB_PATH
    orig_apt = apt_mod.DB_PATH
    auth_db.AUTH_DB_PATH = tmp / "auth.db"
    apt_mod.DB_PATH = tmp / "appointments.db"

    _login_attempts.clear()

    with TestClient(app) as client:
        tokens: dict[Role, str] = {}
        users: dict[Role, dict] = {}
        for role in Role:
            u = auth_db.create_user(
                f"user_{role.value}",
                hash_password("ValidPass@123"),
                role.value,
            )
            users[role] = u
            tokens[role] = create_access_token(u["id"], u["username"], role.value)

        # Inactive user for 401/403 checks
        inactive = auth_db.create_user("user_inactive", hash_password("ValidPass@123"), Role.VIEWER.value)
        auth_db.update_user(inactive["id"], is_active=0)
        inactive_token = create_access_token(inactive["id"], inactive["username"], Role.VIEWER.value)

        yield {
            "client": client,
            "tokens": tokens,
            "users": users,
            "inactive_token": inactive_token,
            "auth_db": auth_db,
        }

    auth_db.AUTH_DB_PATH = orig_auth
    apt_mod.DB_PATH = orig_apt
    _login_attempts.clear()


def _send_route_request(client: TestClient, method: str, path: str, headers: dict):
    """Send a valid minimal payload for each protected route."""
    if method == "GET":
        return client.get(path, headers=headers)
    if path == "/api/predict":
        return client.post(path, headers=headers, json={
            "Gender": "F",
            "ScheduledDay": "2016-04-29T08:00:00Z",
            "AppointmentDay": "2016-05-03",
            "Age": 35,
        })
    if path == "/api/explain":
        return client.post(path, headers=headers, json={
            "Gender": "F",
            "ScheduledDay": "2016-04-29T08:00:00Z",
            "AppointmentDay": "2016-05-03",
            "Age": 35,
        })
    if path == "/api/predict/batch":
        csv_bytes = b"Gender,ScheduledDay,AppointmentDay,Age\nF,2016-04-29T08:00:00Z,2016-05-03,35\n"
        return client.post(
            path,
            headers=headers,
            files={"file": ("batch.csv", io.BytesIO(csv_bytes), "text/csv")},
        )
    if path == "/api/monitoring/drift":
        csv_bytes = b"Age,Gender\n35,F\n42,M\n"
        return client.post(
            path,
            headers=headers,
            files={"file": ("drift.csv", io.BytesIO(csv_bytes), "text/csv")},
        )
    if path == "/api/simulator":
        return client.post(path, headers=headers, json={
            "monthly_appointments": 500,
            "noshow_rate": 0.2,
        })
    if path == "/api/interventions/plan":
        return client.post(path, headers=headers, json={
            "appointments": [
                {"appointment_id": "A1", "patient_id": "P1", "prob_noshow": 0.75, "risk_category": "High"}
            ],
            "daily_capacity": 10,
        })
    if path == "/api/appointments":
        return client.post(path, headers=headers, json={
            "patient_id": "SYNTH-001",
            "patient_name": "Synthetic Patient",
            "gender": "F",
            "age": 40,
            "scheduled_day": "2016-04-29",
            "appointment_day": "2016-05-03",
        })
    raise AssertionError(f"Unhandled route in test helper: {method} {path}")


# ── 1. Parameterised Role × Route Permission Matrix ────────────────────

@pytest.mark.parametrize("role", list(Role), ids=lambda r: r.value)
@pytest.mark.parametrize("method,path,required_perm", ROUTE_PERMISSION_MAP)
def test_permission_matrix(rbac_env, role: Role, method: str, path: str, required_perm: Permission):
    client: TestClient = rbac_env["client"]
    token = rbac_env["tokens"][role]
    headers = {"Authorization": f"Bearer {token}"}

    resp = _send_route_request(client, method, path, headers)
    allowed = required_perm in ROLE_PERMISSIONS[role]

    if allowed:
        assert resp.status_code not in (401, 403), (
            f"Expected {role.value} to access {method} {path} ({required_perm.value}), got {resp.status_code}: {resp.text}"
        )
        from backend.app.core.config import settings
        model_optional = path in ("/api/predict", "/api/explain", "/api/predict/batch") and not settings.model_exists
        metadata_optional = path == "/api/models/metadata" and not settings.metadata_path.exists()
        expected_ok = (200, 201, 503) if model_optional else ((200, 404) if metadata_optional else (200, 201))
        assert resp.status_code in expected_ok, (
            f"Unexpected status for allowed route {method} {path}: {resp.status_code}: {resp.text}"
        )
    else:
        assert resp.status_code == 403, (
            f"Expected 403 for {role.value} on {method} {path} ({required_perm.value}), got {resp.status_code}"
        )
        assert resp.json().get("detail") == "Insufficient permissions"


@pytest.mark.parametrize("role", list(Role), ids=lambda r: r.value)
def test_appointment_delete_permission_matrix(rbac_env, role: Role):
    client: TestClient = rbac_env["client"]
    admin_headers = {"Authorization": f"Bearer {rbac_env['tokens'][Role.ADMIN]}"}
    role_headers = {"Authorization": f"Bearer {rbac_env['tokens'][role]}"}

    created = client.post("/api/appointments", headers=admin_headers, json={
        "patient_id": "DEL-001",
        "patient_name": "Delete Target",
        "gender": "M",
        "age": 50,
        "scheduled_day": "2016-04-29",
        "appointment_day": "2016-05-03",
    })
    assert created.status_code == 201
    apt_id = created.json()["id"]

    resp = client.delete(f"/api/appointments/{apt_id}", headers=role_headers)
    if Permission.APPOINTMENTS_DELETE in ROLE_PERMISSIONS[role]:
        assert resp.status_code == 200
        assert resp.json()["deleted"] == apt_id
    else:
        assert resp.status_code == 403


@pytest.mark.parametrize("role", list(Role), ids=lambda r: r.value)
def test_appointment_patch_permission_matrix(rbac_env, role: Role):
    client: TestClient = rbac_env["client"]
    admin_headers = {"Authorization": f"Bearer {rbac_env['tokens'][Role.ADMIN]}"}
    role_headers = {"Authorization": f"Bearer {rbac_env['tokens'][role]}"}

    created = client.post("/api/appointments", headers=admin_headers, json={
        "patient_id": "PATCH-001",
        "patient_name": "Patch Target",
        "gender": "F",
        "age": 28,
        "scheduled_day": "2016-04-29",
        "appointment_day": "2016-05-03",
    })
    assert created.status_code == 201
    apt_id = created.json()["id"]

    resp = client.patch(f"/api/appointments/{apt_id}", headers=role_headers, json={"status": "reminded"})
    if Permission.APPOINTMENTS_CREATE in ROLE_PERMISSIONS[role]:
        assert resp.status_code == 200
        assert resp.json()["status"] == "reminded"
    else:
        assert resp.status_code == 403


# ── 2. Authentication Failure Modes (401, Expired, Tampered, Inactive) ─

@pytest.mark.parametrize("method,path,_perm", ROUTE_PERMISSION_MAP)
def test_unauthenticated_returns_401(rbac_env, method: str, path: str, _perm: Permission):
    client: TestClient = rbac_env["client"]
    resp = _send_route_request(client, method, path, headers={})
    assert resp.status_code == 401
    assert resp.json()["detail"] == "Authentication required"


def test_public_health_requires_no_token(rbac_env):
    resp = rbac_env["client"].get("/api/health")
    assert resp.status_code == 200


def test_expired_token_returns_401(rbac_env):
    user = rbac_env["users"][Role.ADMIN]
    past = datetime.now(UTC) - timedelta(minutes=10)
    expired = jwt.encode(
        {
            "sub": str(user["id"]),
            "username": user["username"],
            "role": user["role"],
            "iat": past - timedelta(minutes=60),
            "exp": past,
        },
        JWT_SECRET,
        algorithm=JWT_ALGORITHM,
    )
    resp = rbac_env["client"].get("/api/dashboard", headers={"Authorization": f"Bearer {expired}"})
    assert resp.status_code == 401


def test_tampered_token_returns_401(rbac_env):
    token = rbac_env["tokens"][Role.VIEWER]
    parts = token.split(".")
    # Corrupt signature
    tampered = f"{parts[0]}.{parts[1]}.{'A' * len(parts[2])}"
    resp = rbac_env["client"].get("/api/dashboard", headers={"Authorization": f"Bearer {tampered}"})
    assert resp.status_code == 401


def test_deactivated_user_token_rejected_and_login_blocked(rbac_env):
    client: TestClient = rbac_env["client"]
    # Existing token must return 401
    resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {rbac_env['inactive_token']}"})
    assert resp.status_code == 401

    # Login attempt by deactivated user returns 403
    _login_attempts.clear()
    login_resp = client.post("/api/auth/login", json={"username": "user_inactive", "password": "ValidPass@123"})
    assert login_resp.status_code == 403


# ── 3. Rate Limiting ───────────────────────────────────────────────────

def test_login_rate_limiting(rbac_env):
    client: TestClient = rbac_env["client"]
    _login_attempts.clear()
    for _ in range(RATE_LIMIT_MAX):
        r = client.post("/api/auth/login", json={"username": "user_viewer", "password": "WrongPassword!"})
        assert r.status_code == 401

    # Next attempt must be rate-limited
    r_blocked = client.post("/api/auth/login", json={"username": "user_viewer", "password": "ValidPass@123"})
    assert r_blocked.status_code == 429
    _login_attempts.clear()


# ── 4. Row-level Data Protection ───────────────────────────────────────

def test_analyst_and_viewer_receive_no_patient_level_data(rbac_env):
    client: TestClient = rbac_env["client"]
    for role in (Role.ANALYST, Role.VIEWER):
        headers = {"Authorization": f"Bearer {rbac_env['tokens'][role]}"}
        # Direct appointment endpoints must return 403
        assert client.get("/api/appointments", headers=headers).status_code == 403
        assert client.post("/api/predict", headers=headers, json={
            "Gender": "F", "ScheduledDay": "2016-04-29T08:00:00Z", "AppointmentDay": "2016-05-03", "Age": 35
        }).status_code == 403

        # Aggregate endpoints must contain no row-level patient records or PII
        for ep in ("/api/dashboard", "/api/dataset/summary", "/api/models"):
            resp = client.get(ep, headers=headers)
            assert resp.status_code == 200
            payload = resp.json()
            assert "appointments" not in payload
            assert "records" not in payload
            assert "patient_id" not in resp.text.lower()
            assert "patient_name" not in resp.text.lower()


def test_front_desk_sees_limited_patient_fields_only(rbac_env):
    client: TestClient = rbac_env["client"]
    admin_h = {"Authorization": f"Bearer {rbac_env['tokens'][Role.ADMIN]}"}
    fd_h = {"Authorization": f"Bearer {rbac_env['tokens'][Role.FRONT_DESK]}"}

    client.post("/api/appointments", headers=admin_h, json={
        "patient_id": "FD-CHECK-1",
        "patient_name": "Front Desk Patient",
        "gender": "F",
        "age": 44,
        "scheduled_day": "2016-04-29",
        "appointment_day": "2016-05-03",
        "scholarship": 1,
        "hipertension": 1,
        "diabetes": 1,
    })

    resp = client.get("/api/appointments", headers=fd_h)
    assert resp.status_code == 200
    apts = resp.json()["appointments"]
    assert len(apts) >= 1
    row = apts[0]
    # Allowed limited fields
    assert "patient_id" in row
    assert "patient_name" in row
    assert "appointment_day" in row
    assert "status" in row
    # Restricted clinical/internal fields must not be leaked
    for forbidden_field in ("gender", "age", "scholarship", "hipertension", "diabetes", "alcoholism", "handcap", "prob_noshow"):
        assert forbidden_field not in row


# ── 5. Admin User Management & Audit Log Verification ──────────────────

def test_user_management_and_audit_log_no_pii(rbac_env):
    client: TestClient = rbac_env["client"]
    admin_h = {"Authorization": f"Bearer {rbac_env['tokens'][Role.ADMIN]}"}
    clinician_h = {"Authorization": f"Bearer {rbac_env['tokens'][Role.CLINICIAN]}"}

    # Non-admin cannot access user management or audit log
    assert client.get("/api/auth/users", headers=clinician_h).status_code == 403
    assert client.post("/api/auth/users", headers=clinician_h, json={
        "username": "unauth_new", "password": "Password@123", "role": "viewer"
    }).status_code == 403
    assert client.get("/api/audit", headers=clinician_h).status_code == 403

    # Admin creates, updates role, and deactivates user
    create_resp = client.post("/api/auth/users", headers=admin_h, json={
        "username": "managed_user", "password": "Password@123", "role": "viewer"
    })
    assert create_resp.status_code == 201
    uid = create_resp.json()["id"]

    patch_resp = client.patch(f"/api/auth/users/{uid}", headers=admin_h, json={
        "role": "analyst", "is_active": False
    })
    assert patch_resp.status_code == 200
    assert patch_resp.json()["role"] == "analyst"
    assert patch_resp.json()["is_active"] == 0

    # Login and verify audit log records login, creation, denial, and no patient names/IDs
    _login_attempts.clear()
    login_ok = client.post("/api/auth/login", json={"username": "user_admin", "password": "ValidPass@123"})
    assert login_ok.status_code == 200
    std_exp = jwt.decode(login_ok.json()["access_token"], JWT_SECRET, algorithms=[JWT_ALGORITHM])["exp"]

    login_rem = client.post(
        "/api/auth/login",
        json={"username": "user_admin", "password": "ValidPass@123", "remember_me": True},
    )
    assert login_rem.status_code == 200
    rem_exp = jwt.decode(login_rem.json()["access_token"], JWT_SECRET, algorithms=[JWT_ALGORITHM])["exp"]
    assert rem_exp > std_exp

    audit_resp = client.get("/api/audit?limit=200", headers=admin_h)
    assert audit_resp.status_code == 200
    entries = audit_resp.json()["entries"]
    actions = {e["action"] for e in entries}
    assert {"login_success", "access_denied", "user_created", "user_updated", "appointment_created"}.issubset(actions)

    # Confirm no patient-identifying details leaked into audit log
    audit_blob = audit_resp.text
    for pii_marker in ("Front Desk Patient", "Synthetic Patient", "Delete Target", "Patch Target", "FD-CHECK-1", "SYNTH-001"):
        assert pii_marker not in audit_blob
