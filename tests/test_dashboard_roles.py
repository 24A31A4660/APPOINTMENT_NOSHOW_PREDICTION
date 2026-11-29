"""
tests/test_dashboard_roles.py — Strict role-filtered GET /api/dashboard & RBAC tests.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from backend.app.auth.permissions import ROLE_PERMISSIONS, Permission, Role
from backend.app.auth.security import create_access_token, hash_password
from backend.app.core.config import settings
from backend.app.services.dashboard_service import ROLE_DASHBOARD_WIDGETS, SAFETY_NOTICE

PATIENT_KEYS = {
    "appointments",
    "high_risk_appointments",
    "upcoming_appointments",
    "follow_up_queue",
    "patient_id",
    "patient_name",
    "appointment_id",
    "appointment_ref",
}

FORBIDDEN_BY_ROLE: dict[Role, set[str]] = {
    Role.ADMIN: {
        "risk_counts",
        "high_risk_appointments",
        "risk_drivers",
        "follow_up_queue",
        "intervention_summary",
        "batch_shortcut",
        "operational_counts",
        "upcoming_appointments",
        "fairness_summary",
        "drift_status",
    },
    Role.CLINICIAN: {
        "dataset",
        "model",
        "model_performance",
        "risk_distribution",
        "insights",
        "system_health",
        "follow_up_queue",
        "intervention_summary",
        "batch_shortcut",
        "operational_counts",
        "upcoming_appointments",
        "fairness_summary",
        "drift_status",
    },
    Role.CARE_COORDINATOR: {
        "dataset",
        "model",
        "model_performance",
        "risk_distribution",
        "insights",
        "system_health",
        "risk_counts",
        "high_risk_appointments",
        "risk_drivers",
        "operational_counts",
        "upcoming_appointments",
        "fairness_summary",
        "drift_status",
    },
    Role.FRONT_DESK: {
        "dataset",
        "model",
        "model_performance",
        "risk_distribution",
        "insights",
        "system_health",
        "risk_counts",
        "high_risk_appointments",
        "risk_drivers",
        "follow_up_queue",
        "intervention_summary",
        "batch_shortcut",
        "fairness_summary",
        "drift_status",
    },
    Role.ANALYST: {
        "dataset",
        "model",
        "model_performance",
        "insights",
        "system_health",
        "risk_counts",
        "high_risk_appointments",
        "risk_drivers",
        "follow_up_queue",
        "intervention_summary",
        "batch_shortcut",
        "operational_counts",
        "upcoming_appointments",
    },
    Role.VIEWER: {
        "dataset",
        "model",
        "model_performance",
        "system_health",
        "risk_counts",
        "high_risk_appointments",
        "risk_drivers",
        "follow_up_queue",
        "intervention_summary",
        "batch_shortcut",
        "operational_counts",
        "upcoming_appointments",
        "fairness_summary",
        "drift_status",
    },
}


def _collect_dict_keys(obj: Any) -> set[str]:
    keys: set[str] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            keys.add(str(k))
            keys.update(_collect_dict_keys(v))
    elif isinstance(obj, list):
        for item in obj:
            keys.update(_collect_dict_keys(item))
    return keys


@pytest.fixture(scope="module")
def dashboard_env(tmp_path_factory):
    import backend.app.api.appointments as apt_mod
    import backend.app.auth.database as auth_db
    from backend.main import app

    tmp = tmp_path_factory.mktemp("dash_roles")
    orig_auth = auth_db.AUTH_DB_PATH
    orig_apt = apt_mod.DB_PATH
    auth_db.AUTH_DB_PATH = tmp / "auth.db"
    apt_mod.DB_PATH = tmp / "appointments.db"

    with TestClient(app) as client:
        headers_by_role: dict[Role, dict[str, str]] = {}
        for role in Role:
            u = auth_db.create_user(
                f"dash_{role.value}",
                hash_password("DashPass!123"),
                role.value,
            )
            tok = create_access_token(u["id"], u["username"], role.value)
            headers_by_role[role] = {"Authorization": f"Bearer {tok}"}

        yield client, headers_by_role

    auth_db.AUTH_DB_PATH = orig_auth
    apt_mod.DB_PATH = orig_apt


def test_dashboard_unauthenticated_returns_401(dashboard_env) -> None:
    client, _ = dashboard_env
    resp = client.get("/api/dashboard")
    assert resp.status_code == 401


@pytest.mark.parametrize("role", list(Role), ids=lambda r: r.value)
def test_dashboard_role_payload_strict_filtering(dashboard_env, role: Role) -> None:
    client, headers_by_role = dashboard_env
    resp = client.get("/api/dashboard", headers=headers_by_role[role])
    assert resp.status_code == 200
    body = resp.json()

    assert body["role"] == role.value
    assert body["safety_notice"] == SAFETY_NOTICE
    assert body["widgets"] == list(ROLE_DASHBOARD_WIDGETS[role])

    # Every declared widget key must be present (no dangling config)
    for widget_key in ROLE_DASHBOARD_WIDGETS[role]:
        assert widget_key in body, f"Missing widget key {widget_key!r} for {role.value}"

    # No forbidden widget key from another role may leak
    for forbidden_key in FORBIDDEN_BY_ROLE[role]:
        assert forbidden_key not in body, (
            f"Role {role.value} unexpectedly received forbidden key {forbidden_key!r}"
        )


def test_analyst_and_viewer_contain_zero_patient_level_fields(dashboard_env) -> None:
    client, headers_by_role = dashboard_env
    for role in (Role.ANALYST, Role.VIEWER):
        resp = client.get("/api/dashboard", headers=headers_by_role[role])
        assert resp.status_code == 200
        body = resp.json()
        all_keys = _collect_dict_keys(body)
        leaked = PATIENT_KEYS & all_keys
        assert not leaked, f"Role {role.value} leaked patient-level keys: {leaked}"

    # Viewer insights must not mention selected model or CARE methodology
    viewer_body = client.get("/api/dashboard", headers=headers_by_role[Role.VIEWER]).json()
    assert all("model" not in item["id"] for item in viewer_body["insights"])
    assert len(viewer_body["kpis"]) == 4


def test_front_desk_upcoming_appointments_stripped_to_limited_fields(dashboard_env) -> None:
    client, headers_by_role = dashboard_env
    resp = client.get("/api/dashboard", headers=headers_by_role[Role.FRONT_DESK])
    assert resp.status_code == 200
    body = resp.json()

    allowed_row_fields = {
        "appointment_ref",
        "display_name",
        "date",
        "time_label",
        "reminder_status",
        "risk_flag",
    }
    for row in body["upcoming_appointments"]:
        assert set(row.keys()) == allowed_row_fields
        assert "prob_noshow" not in row
        assert "diabetes" not in row
        assert "hipertension" not in row


def test_clinician_receives_selected_date_risks_and_shap_without_unique_patients(dashboard_env) -> None:
    from backend.app.services import dashboard_service

    client, headers_by_role = dashboard_env
    synthetic_csv = Path(__file__).parent / "fixtures" / "synthetic_appointments.csv"
    orig_csv = settings.RAW_CSV
    orig_cache_key = dashboard_service._DATASET_CACHE.get("key")
    orig_cache_payload = dashboard_service._DATASET_CACHE.get("payload")
    using_synthetic = not Path(orig_csv).exists()
    if using_synthetic:
        settings.RAW_CSV = str(synthetic_csv)
        dashboard_service._DATASET_CACHE["key"] = None
        dashboard_service._DATASET_CACHE["payload"] = None
    try:
        # Default uses latest appointment date in dataset (not wall clock)
        default_resp = client.get("/api/dashboard", headers=headers_by_role[Role.CLINICIAN]).json()
        assert default_resp["selected_date"] == default_resp["available_dates"][-1]
        assert len(default_resp["kpis"]) == 3
        kpi_ids = {k["id"] for k in default_resp["kpis"]}
        assert "unique_patients" not in kpi_ids

        # Selecting an earlier dataset date updates KPIs, risk counts, and SHAP drivers cleanly
        earlier = default_resp["available_dates"][0]
        filtered = client.get(
            f"/api/dashboard?date={earlier}", headers=headers_by_role[Role.CLINICIAN]
        ).json()
        assert filtered["selected_date"] == earlier
        assert filtered["risk_counts"]["selected_date"] == earlier
        assert filtered["risk_drivers"] is not None
        assert len(filtered["risk_drivers"]["drivers"]) > 0
    finally:
        if using_synthetic:
            settings.RAW_CSV = orig_csv
            dashboard_service._DATASET_CACHE["key"] = orig_cache_key
            dashboard_service._DATASET_CACHE["payload"] = orig_cache_payload


def test_updated_sidebar_and_route_permissions(dashboard_env) -> None:
    client, headers_by_role = dashboard_env

    # Ablation denied to viewer (403), allowed to analyst & admin
    assert client.get("/api/models/ablation", headers=headers_by_role[Role.VIEWER]).status_code == 403
    assert client.get("/api/models/ablation", headers=headers_by_role[Role.ANALYST]).status_code == 200
    assert client.get("/api/models/ablation", headers=headers_by_role[Role.ADMIN]).status_code == 200

    # Dataset summary denied to clinician & care_coordinator (403)
    assert client.get("/api/dataset/summary", headers=headers_by_role[Role.CLINICIAN]).status_code == 403
    assert client.get("/api/dataset/summary", headers=headers_by_role[Role.CARE_COORDINATOR]).status_code == 403
    assert Permission.LIMITATIONS_VIEW not in ROLE_PERMISSIONS[Role.FRONT_DESK]


def test_clinician_shap_works_with_synthetic_fixture(
    dashboard_env, monkeypatch: pytest.MonkeyPatch
) -> None:
    from backend.app.services import dashboard_service

    synthetic_csv = Path(__file__).parent / "fixtures" / "synthetic_appointments.csv"
    monkeypatch.setattr(settings, "RAW_CSV", str(synthetic_csv))
    monkeypatch.setitem(dashboard_service._DATASET_CACHE, "key", None)
    monkeypatch.setitem(dashboard_service._DATASET_CACHE, "payload", None)

    client, headers_by_role = dashboard_env
    resp = client.get("/api/dashboard", headers=headers_by_role[Role.CLINICIAN])
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["available_dates"]) == 10
    assert body["risk_counts"]["total"] == 4
    assert body["risk_drivers"] is not None
    assert len(body["risk_drivers"]["drivers"]) > 0
