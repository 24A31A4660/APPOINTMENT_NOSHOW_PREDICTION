"""
tests/test_audit_fixes.py — Regression tests for security hardening and bug fixes.
"""
from __future__ import annotations

import io
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient

from backend.app.api import appointments as apt_mod
from backend.app.api import explainability as explain_mod
from backend.app.api import predict as predict_mod
from backend.app.auth import database as auth_db
from backend.app.auth.security import (
    JWT_ALGORITHM,
    JWT_SECRET,
    create_access_token,
    hash_password,
    reset_all_rate_limits,
)
from backend.main import app


@pytest.fixture()
def isolated_dbs(tmp_path):
    orig_auth = auth_db.AUTH_DB_PATH
    orig_apt = apt_mod.DB_PATH

    auth_db.AUTH_DB_PATH = tmp_path / "auth.db"
    apt_mod.DB_PATH = tmp_path / "appointments.db"
    auth_db.init_auth_tables()
    reset_all_rate_limits()

    try:
        with TestClient(app) as client:
            yield client
    finally:
        reset_all_rate_limits()
        auth_db.AUTH_DB_PATH = orig_auth
        apt_mod.DB_PATH = orig_apt


def _create_user_and_headers(username: str, role: str) -> tuple[dict, dict[str, str]]:
    user = auth_db.create_user(
        username=username,
        password_hash=hash_password("StrongTestPass!123"),
        role=role,
        full_name=f"Test {role}",
        email=f"{username}@clinic.example",
    )
    token = create_access_token(user_id=int(user["id"]), username=user["username"], role=role)
    return user, {"Authorization": f"Bearer {token}"}


def test_dashboard_loads_db_appointments_for_coordinator_and_front_desk(isolated_dbs: TestClient):
    _, admin_headers = _create_user_and_headers("admin_u", "admin")
    _, coord_headers = _create_user_and_headers("coord_u", "care_coordinator")
    _, desk_headers = _create_user_and_headers("desk_u", "front_desk")

    create_resp = isolated_dbs.post(
        "/api/appointments",
        headers=admin_headers,
        json={
            "patient_id": "P-DB-101",
            "scheduled_day": "2026-06-10",
            "appointment_day": "2026-06-15",
            "age": 44,
            "gender": "F",
            "neighbourhood": "CENTRO",
        },
    )
    assert create_resp.status_code == 201
    apt_id = create_resp.json()["id"]
    apt_ref = f"APT-{apt_id}"

    patch_resp = isolated_dbs.patch(
        f"/api/appointments/{apt_id}",
        headers=admin_headers,
        json={"risk_category": "High", "prob_noshow": 0.82},
    )
    assert patch_resp.status_code == 200

    coord_dash = isolated_dbs.get("/api/dashboard", headers=coord_headers)
    assert coord_dash.status_code == 200
    coord_queue = coord_dash.json().get("follow_up_queue", [])
    assert any(
        item.get("appointment_ref") == apt_ref or item.get("appointment_id") == apt_ref
        for item in coord_queue
    )

    desk_dash = isolated_dbs.get("/api/dashboard", headers=desk_headers)
    assert desk_dash.status_code == 200
    upcoming = desk_dash.json().get("upcoming_appointments", [])
    matching = [item for item in upcoming if item.get("appointment_ref") == apt_ref]
    assert matching
    assert set(matching[0].keys()) == {
        "appointment_ref",
        "display_name",
        "date",
        "time_label",
        "reminder_status",
        "risk_flag",
    }


def test_appointments_filtered_total_and_input_bounds(isolated_dbs: TestClient):
    _, admin_headers = _create_user_and_headers("admin_apt", "admin")

    first = isolated_dbs.post(
        "/api/appointments",
        headers=admin_headers,
        json={
            "patient_id": "P-HIGH-1",
            "scheduled_day": "2026-06-01",
            "appointment_day": "2026-06-10",
            "age": 30,
            "gender": "M",
        },
    )
    second = isolated_dbs.post(
        "/api/appointments",
        headers=admin_headers,
        json={
            "patient_id": "P-LOW-2",
            "scheduled_day": "2026-06-01",
            "appointment_day": "2026-06-11",
            "age": 52,
            "gender": "F",
        },
    )
    assert first.status_code == 201
    assert second.status_code == 201

    high_id = first.json()["id"]
    low_id = second.json()["id"]
    assert (
        isolated_dbs.patch(
            f"/api/appointments/{high_id}",
            headers=admin_headers,
            json={"risk_category": "High", "prob_noshow": 0.81},
        ).status_code
        == 200
    )
    assert (
        isolated_dbs.patch(
            f"/api/appointments/{low_id}",
            headers=admin_headers,
            json={"risk_category": "Low", "prob_noshow": 0.12},
        ).status_code
        == 200
    )

    filtered = isolated_dbs.get("/api/appointments?risk=High", headers=admin_headers)
    assert filtered.status_code == 200
    body = filtered.json()
    assert body["total"] == 1
    assert len(body["appointments"]) == 1
    assert body["appointments"][0]["risk_category"] == "High"

    assert isolated_dbs.get("/api/appointments?limit=0", headers=admin_headers).status_code == 422
    assert isolated_dbs.get("/api/appointments?limit=501", headers=admin_headers).status_code == 422
    assert isolated_dbs.get("/api/appointments?offset=-1", headers=admin_headers).status_code == 422

    too_long_patient = isolated_dbs.post(
        "/api/appointments",
        headers=admin_headers,
        json={
            "patient_id": "P" * 101,
            "scheduled_day": "2026-06-01",
            "appointment_day": "2026-06-10",
            "age": 30,
            "gender": "M",
        },
    )
    assert too_long_patient.status_code == 422

    invalid_prob = isolated_dbs.patch(
        f"/api/appointments/{high_id}",
        headers=admin_headers,
        json={"prob_noshow": 1.5},
    )
    assert invalid_prob.status_code == 422


def test_audit_log_pagination_bounds(isolated_dbs: TestClient):
    _, admin_headers = _create_user_and_headers("admin_audit", "admin")

    assert isolated_dbs.get("/api/audit?limit=0", headers=admin_headers).status_code == 422
    assert isolated_dbs.get("/api/audit?limit=501", headers=admin_headers).status_code == 422
    assert isolated_dbs.get("/api/audit?offset=-1", headers=admin_headers).status_code == 422
    assert isolated_dbs.get("/api/audit?limit=10&offset=0", headers=admin_headers).status_code == 200


def test_admin_create_user_email_and_self_lockout_guard(isolated_dbs: TestClient):
    admin_user, admin_headers = _create_user_and_headers("admin_mgr", "admin")

    created = isolated_dbs.post(
        "/api/auth/users",
        headers=admin_headers,
        json={
            "username": "dr_jane",
            "password": "ValidPassword!99",
            "role": "clinician",
            "full_name": "Dr. Jane",
            "email": "  Jane@Clinic.COM ",
        },
    )
    assert created.status_code == 201
    created_data = created.json()
    assert created_data["full_name"] == "Dr. Jane"
    assert created_data["email"] == "jane@clinic.com"

    dup_email = isolated_dbs.post(
        "/api/auth/users",
        headers=admin_headers,
        json={
            "username": "dr_jane_2",
            "password": "ValidPassword!99",
            "role": "clinician",
            "email": "JANE@clinic.com",
        },
    )
    assert dup_email.status_code == 409

    bad_email = isolated_dbs.post(
        "/api/auth/users",
        headers=admin_headers,
        json={
            "username": "dr_bad_mail",
            "password": "ValidPassword!99",
            "role": "clinician",
            "email": "not-an-email",
        },
    )
    assert bad_email.status_code == 422

    self_deactivate = isolated_dbs.patch(
        f"/api/auth/users/{admin_user['id']}",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert self_deactivate.status_code == 400

    self_demote = isolated_dbs.patch(
        f"/api/auth/users/{admin_user['id']}",
        headers=admin_headers,
        json={"role": "viewer"},
    )
    assert self_demote.status_code == 400


def test_malformed_jwt_sub_returns_401(isolated_dbs: TestClient):
    token = jwt.encode(
        {
            "sub": "not-an-int",
            "username": "ghost",
            "role": "admin",
            "exp": datetime.now(UTC) + timedelta(minutes=5),
        },
        JWT_SECRET,
        algorithm=JWT_ALGORITHM,
    )
    resp = isolated_dbs.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 401


def test_predict_and_explain_500_errors_are_sanitized(isolated_dbs: TestClient, monkeypatch: pytest.MonkeyPatch):
    _, clinician_headers = _create_user_and_headers("clinician_err", "clinician")
    _, admin_headers = _create_user_and_headers("admin_err", "admin")

    def boom():
        raise RuntimeError("secret_internal_path:/var/db/secret")

    monkeypatch.setattr(predict_mod, "get_artifact", boom)
    monkeypatch.setattr(explain_mod, "get_artifact", boom)

    sample = {
        "Gender": "F",
        "ScheduledDay": "2026-05-01",
        "AppointmentDay": "2026-05-03",
        "Age": 35,
    }

    r_pred = isolated_dbs.post("/api/predict", headers=clinician_headers, json=sample)
    assert r_pred.status_code == 500
    assert r_pred.json()["detail"] == "Internal server error"

    r_exp = isolated_dbs.post("/api/explain", headers=clinician_headers, json=sample)
    assert r_exp.status_code == 500
    assert r_exp.json()["detail"] == "Internal server error"

    csv_bytes = b"Gender,ScheduledDay,AppointmentDay,Age\nF,2026-05-01,2026-05-03,35\n"
    r_batch = isolated_dbs.post(
        "/api/predict/batch",
        headers=admin_headers,
        files={"file": ("batch.csv", io.BytesIO(csv_bytes), "text/csv")},
    )
    assert r_batch.status_code == 500
    assert r_batch.json()["detail"] == "Internal server error"

    r_bad_csv = isolated_dbs.post(
        "/api/predict/batch",
        headers=admin_headers,
        files={"file": ("bad.csv", io.BytesIO(b"\xff\xfe\x00"), "text/csv")},
    )
    assert r_bad_csv.status_code == 400
    assert r_bad_csv.json()["detail"] == "Invalid CSV file"


def test_monitoring_drift_size_cap_and_non_numeric_csv(isolated_dbs: TestClient):
    _, analyst_headers = _create_user_and_headers("analyst_mon", "analyst")

    oversized = b"a" * (10 * 1024 * 1024 + 1)
    r_big = isolated_dbs.post(
        "/api/monitoring/drift",
        headers=analyst_headers,
        files={"file": ("big.csv", io.BytesIO(oversized), "text/csv")},
    )
    assert r_big.status_code == 413

    non_numeric = b"Age,Gender\nabc,F\n,M\n"
    r_non_num = isolated_dbs.post(
        "/api/monitoring/drift",
        headers=analyst_headers,
        files={"file": ("non_num.csv", io.BytesIO(non_numeric), "text/csv")},
    )
    assert r_non_num.status_code == 200
    non_num_report = r_non_num.json()["drift_report"]
    assert non_num_report["age_drift"]["new_mean"] is None
    assert non_num_report["age_drift"]["shift"] is None
    assert non_num_report["age_drift"]["alert"] is False

    empty_csv = b"Age,Gender\n"
    r_empty = isolated_dbs.post(
        "/api/monitoring/drift",
        headers=analyst_headers,
        files={"file": ("empty.csv", io.BytesIO(empty_csv), "text/csv")},
    )
    assert r_empty.status_code == 200
    empty_report = r_empty.json()["drift_report"]
    assert empty_report["rows"] == 0
    assert empty_report["missing_pct"] == {"Age": 0.0, "Gender": 0.0}


def test_interventions_plan_max_length_limit(isolated_dbs: TestClient):
    _, coord_headers = _create_user_and_headers("coord_int", "care_coordinator")
    oversized_items = [
        {"appointment_id": f"A{i}", "prob_noshow": 0.5, "risk_category": "Moderate"}
        for i in range(10_001)
    ]
    resp = isolated_dbs.post(
        "/api/interventions/plan",
        headers=coord_headers,
        json={"appointments": oversized_items},
    )
    assert resp.status_code == 422
