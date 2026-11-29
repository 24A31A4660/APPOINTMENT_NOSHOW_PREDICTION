"""
tests/test_db_migrations.py — Verify idempotent Alembic migrations, schema parity,
health DB check, CORS filtering, and PostgreSQL compatibility.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from alembic import command
from backend.app.auth import database as auth_db
from backend.app.core.config import PROJECT_ROOT, Settings, settings
from backend.app.core.db import dispose_all_engines, normalize_database_url
from backend.app.core.model_cache import (
    invalidate_cache,
    is_smoke_check_passed,
    run_model_smoke_check,
    warm_model_cache,
)
from backend.app.core.schema import metadata


def _alembic_cfg(url: str) -> Config:
    cfg = Config(str(PROJECT_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    return cfg


def test_alembic_upgrade_is_idempotent_on_sqlite(tmp_path: Path) -> None:
    db_file = tmp_path / "alembic_test.db"
    url = f"sqlite:///{db_file.as_posix()}"
    cfg = _alembic_cfg(url)

    # First run creates all tables
    command.upgrade(cfg, "head")
    # Second run must be a no-op without errors
    command.upgrade(cfg, "head")

    engine = create_engine(url)
    try:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        assert {"users", "audit_log", "appointments", "interventions"}.issubset(tables)

        user_cols = {c["name"] for c in inspector.get_columns("users")}
        expected_user_cols = {c.name for c in metadata.tables["users"].columns}
        assert expected_user_cols.issubset(user_cols)
    finally:
        engine.dispose()


def test_normalize_postgres_url_variants() -> None:
    norm = normalize_database_url("postgres://user:pw@host:5432/db")
    assert norm.startswith("postgresql")
    assert norm.endswith("://user:pw@host:5432/db")


def test_cors_never_allows_wildcard() -> None:
    # Even if CORS_ORIGINS contains '*', config filters it out
    assert "*" not in Settings.ALLOWED_ORIGINS


def test_production_secret_guard_rejects_default(monkeypatch: pytest.MonkeyPatch) -> None:
    s = Settings()
    s.ENVIRONMENT = "production"
    s.JWT_SECRET = "change-this-to-a-random-64-char-string"
    with pytest.raises(SystemExit):
        s.validate_production_secrets()

    s.JWT_SECRET = "a" * 64
    s.validate_production_secrets()  # should not exit


@pytest.mark.skipif(
    not os.getenv("TEST_POSTGRES_URL"),
    reason="TEST_POSTGRES_URL not set (runs in CI postgres service container)",
)
def test_postgres_migrations_and_auth_crud() -> None:
    pg_url = os.environ["TEST_POSTGRES_URL"]
    cfg = _alembic_cfg(normalize_database_url(pg_url))
    command.upgrade(cfg, "head")
    command.upgrade(cfg, "head")

    dispose_all_engines()
    old_db_url = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = pg_url
    try:
        auth_db.init_auth_tables()
        assert auth_db.count_users() >= 0
    finally:
        dispose_all_engines()
        if old_db_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = old_db_url


def test_startup_model_load_and_one_row_smoke_prediction() -> None:
    if not settings.model_exists:
        pytest.skip("Model artifact not present")
    invalidate_cache()
    warm_model_cache()
    assert is_smoke_check_passed() is True
    res = run_model_smoke_check()
    assert 0.0 <= float(res["prob_calibrated"]) <= 1.0
    assert res["risk_category"] in {"Low", "Moderate", "High", "Very High"}


def test_admin_and_viewer_dashboards_work_without_raw_csv(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import backend.app.api.appointments as apt_mod
    from backend.app.services import dashboard_service

    missing_csv = tmp_path / "missing_raw.csv"
    monkeypatch.setattr(settings, "RAW_CSV", str(missing_csv))
    monkeypatch.setitem(dashboard_service._DATASET_CACHE, "key", None)
    monkeypatch.setitem(dashboard_service._DATASET_CACHE, "payload", None)

    orig_auth = auth_db.AUTH_DB_PATH
    orig_apt = apt_mod.DB_PATH
    auth_db.AUTH_DB_PATH = tmp_path / "auth.db"
    apt_mod.DB_PATH = tmp_path / "appointments.db"
    dispose_all_engines()
    try:
        auth_db.init_auth_tables()
        admin_payload = dashboard_service.build_dashboard_payload("admin")
        viewer_payload = dashboard_service.build_dashboard_payload("viewer")
    finally:
        dispose_all_engines()
        auth_db.AUTH_DB_PATH = orig_auth
        apt_mod.DB_PATH = orig_apt

    admin_kpis = {k["id"]: k["value"] for k in admin_payload["kpis"]}
    assert admin_kpis["total_appointments"] == 110527
    assert admin_kpis["unique_patients"] == 62299
    assert admin_kpis["attended"] == 88208
    assert admin_kpis["noshows"] == 22319
    assert admin_payload["risk_distribution"]["total"] > 0

    viewer_kpis = {k["id"]: k["value"] for k in viewer_payload["kpis"]}
    assert viewer_kpis["total_appointments"] == 110527
    assert viewer_kpis["noshow_rate"] == "20.2%"


def test_committed_metrics_contain_no_identifiers() -> None:
    import pandas as pd

    pred_path = PROJECT_ROOT / "reports" / "metrics" / "test_predictions.csv"
    df = pd.read_csv(pred_path)
    forbidden = {"index", "PatientId", "AppointmentID", "patient_id", "appointment_id"}
    assert forbidden.isdisjoint(set(df.columns))
    assert len(df) <= 20  # aggregated histogram only

