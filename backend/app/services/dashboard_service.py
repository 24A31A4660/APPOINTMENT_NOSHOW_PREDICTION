"""
backend/app/services/dashboard_service.py — Role-filtered real dashboard payloads.

Single source of truth mapping each RBAC Role to its allowed dashboard widgets
and strictly omitting any fields outside that role's permission scope.
Numbers derive from precomputed JSON/CSV artifacts, SQLite/Postgres, and the
model joblib.  The raw Kaggle CSV is NOT required at runtime: admin and viewer
KPI cards fall back to ``reports/metrics/dataset_summary.json`` (committed,
aggregates only, no patient rows) when the CSV is absent.
"""
from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import select

from backend.app.api import appointments as apt_api
from backend.app.auth import database as auth_db
from backend.app.auth.permissions import Role
from backend.app.core.config import settings
from backend.app.core.schema import appointments_table
from ml.explainability import explain_prediction
from ml.feature_engineering import engineer_features
from ml.predict import _risk_category, load_artifact
from ml.preprocessing import load_and_validate

logger = logging.getLogger(__name__)

SAFETY_NOTICE = "Risk scores support decisions. They never cancel appointments or deny care."
AGE_REFERENCE_MEAN = 37.09

ROLE_DASHBOARD_WIDGETS: dict[Role, tuple[str, ...]] = {
    Role.ADMIN: ("kpis", "risk_distribution", "model_performance", "insights", "system_health"),
    Role.CLINICIAN: ("kpis", "risk_counts", "high_risk_appointments", "risk_drivers"),
    Role.CARE_COORDINATOR: ("kpis", "follow_up_queue", "intervention_summary", "batch_shortcut"),
    Role.FRONT_DESK: ("kpis", "operational_counts", "upcoming_appointments"),
    Role.ANALYST: ("kpis", "risk_distribution", "fairness_summary", "drift_status"),
    Role.VIEWER: ("kpis", "risk_distribution", "insights"),
}

DATE_SELECTOR_ROLES: frozenset[Role] = frozenset({
    Role.CLINICIAN,
    Role.CARE_COORDINATOR,
    Role.FRONT_DESK,
})

FEATURE_LABELS: dict[str, str] = {
    "waiting_days": "Longer wait between booking & visit",
    "consecutive_prev_noshows": "Consecutive prior no-shows",
    "prev_noshow_count": "Prior missed appointments",
    "prev_noshow_rate": "Patient historical no-show rate",
    "ewm_noshow_rate": "Recent weighted no-show trend",
    "recent_noshow_rate": "Recent visit no-show rate",
    "days_since_last_appointment": "Days since last appointment",
    "patient_appointment_frequency": "Visit frequency history",
    "prev_appointment_count": "Prior appointment volume",
    "prev_attendance_rate": "Prior attendance rate",
    "Age": "Patient age",
    "scheduling_hour": "Booking time of day",
    "appointment_weekday": "Appointment day of week",
    "is_same_day": "Same-day scheduling",
    "is_new_patient": "First-time patient (cold start)",
    "chronic_count": "Chronic condition count",
    "Scholarship": "Scholarship enrollment",
    "Hipertension": "Hypertension indicator",
    "Diabetes": "Diabetes indicator",
    "Alcoholism": "Alcoholism indicator",
    "Handcap": "Disability indicator",
    "gender_encoded": "Recorded gender",
}

_DATASET_CACHE: dict[str, Any] = {"key": None, "payload": None}
_SHAP_CACHE: dict[tuple[Any, str], list[dict[str, Any]]] = {}


def _read_dataset_summary() -> dict[str, Any] | None:
    """Read the precomputed aggregate summary (no patient rows).

    This is committed to the repo as ``reports/metrics/dataset_summary.json``
    and allows admin/viewer KPI cards to display cohort statistics even when
    ``data/raw/KaggleV2-May-2016.csv`` is not present on the server.
    """
    path = settings.metrics_dir / "dataset_summary.json"
    if not path.exists():
        return None
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not read dataset_summary.json: %s", exc)
        return None


def _file_mtime(path: Path) -> float | None:
    try:
        return path.stat().st_mtime if path.exists() else None
    except OSError:
        return None


def _get_scored_dataset() -> dict[str, Any]:
    """Load, clean, engineer history features, and score CSV once per file/model change."""
    csv_path = Path(settings.RAW_CSV)
    model_path = settings.model_path
    cache_key = (
        str(csv_path.resolve()),
        _file_mtime(csv_path),
        str(model_path.resolve()),
        _file_mtime(model_path),
    )
    if _DATASET_CACHE["key"] == cache_key and _DATASET_CACHE["payload"] is not None:
        return _DATASET_CACHE["payload"]

    if not csv_path.exists():
        # Fallback: populate raw_stats from the committed precomputed summary
        # so admin/viewer KPI cards still work without the raw CSV.
        summary = _read_dataset_summary()
        raw_stats_fallback: dict[str, Any] | None = None
        if summary:
            raw_stats_fallback = {
                "total_appointments": summary.get("total_appointments"),
                "unique_patients": summary.get("unique_patients"),
                "noshow_count": summary.get("noshow_count"),
                "show_count": summary.get("show_count"),
                "noshow_rate": summary.get("noshow_rate"),
                "date_range": summary.get("date_range", {}),
                "dataset_fingerprint": "precomputed",
                "source": "dataset_summary.json (CSV absent)",
            }
        payload = {
            "available": False,
            "error": "Dataset CSV not found",
            "available_dates": [],
            "raw_stats": raw_stats_fallback,
        }
        _DATASET_CACHE["key"] = cache_key
        _DATASET_CACHE["payload"] = payload
        return payload

    raw_df = pd.read_csv(csv_path, low_memory=False)
    raw_df.columns = raw_df.columns.str.strip()
    raw_noshow = raw_df["No-show"].map({"Yes": 1, "No": 0, 1: 1, 0: 0}).fillna(0).astype(int)

    raw_stats = {
        "total_appointments": int(len(raw_df)),
        "unique_patients": int(raw_df["PatientId"].nunique()) if "PatientId" in raw_df.columns else None,
        "noshow_count": int(raw_noshow.sum()),
        "show_count": int((1 - raw_noshow).sum()),
        "noshow_rate": round(float(raw_noshow.mean()), 10),
        "date_range": {
            "scheduled_min": str(raw_df["ScheduledDay"].min()) if "ScheduledDay" in raw_df.columns else None,
            "scheduled_max": str(raw_df["ScheduledDay"].max()) if "ScheduledDay" in raw_df.columns else None,
            "appointment_min": str(raw_df["AppointmentDay"].min()) if "AppointmentDay" in raw_df.columns else None,
            "appointment_max": str(raw_df["AppointmentDay"].max()) if "AppointmentDay" in raw_df.columns else None,
        },
        "dataset_fingerprint": str(abs(int(pd.util.hash_pandas_object(raw_df).sum())))[:12],
    }

    df, _quality = load_and_validate(csv_path)
    df = df.sort_values(["AppointmentDate", "AppointmentID"]).reset_index(drop=True)
    df["apt_date_str"] = df["AppointmentDate"].dt.strftime("%Y-%m-%d")
    available_dates = sorted(df["apt_date_str"].unique().tolist())

    X_aligned = None
    feature_names: list[str] = []
    art: dict[str, Any] | None = None

    if model_path.exists():
        try:
            art = load_artifact(str(model_path))
            X_feat = engineer_features(df, include_history=True, include_sms=False)
            feature_names = list(art["feature_schema"]["feature_names"])
            ref_vals = art.get("reference_values", {})
            for col in feature_names:
                if col not in X_feat.columns:
                    X_feat[col] = ref_vals.get(col, 0.0)
            X_aligned = X_feat[feature_names]
            probs_raw = art["model"].predict_proba(X_aligned)[:, 1]
            probs_cal = art["calibrator"].predict(probs_raw)
            df["prob_cal"] = probs_cal
            df["risk_category"] = [_risk_category(float(p)) for p in probs_cal]
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to score dashboard dataset cleanly: %s", exc)

    payload = {
        "available": True,
        "cache_key": cache_key,
        "raw_stats": raw_stats,
        "df": df,
        "X_aligned": X_aligned,
        "feature_names": feature_names,
        "artifact": art,
        "available_dates": available_dates,
    }
    _DATASET_CACHE["key"] = cache_key
    _DATASET_CACHE["payload"] = payload
    _SHAP_CACHE.clear()
    return payload


def _read_model_metrics() -> dict[str, Any] | None:
    metrics_path = settings.metrics_dir / "final_metrics.json"
    if not metrics_path.exists():
        return None
    with open(metrics_path, encoding="utf-8") as f:
        m = json.load(f)
    comp_path = settings.metrics_dir / "model_comparison.csv"
    n_models = len(pd.read_csv(comp_path)) if comp_path.exists() else None
    return {
        "selected_model": m.get("model", "N/A"),
        "mode": m.get("mode", "N/A"),
        "n_models_compared": n_models,
        "pr_auc": m.get("pr_auc"),
        "roc_auc": m.get("roc_auc"),
        "recall": m.get("recall"),
        "precision": m.get("precision"),
        "f1": m.get("f1"),
        "brier_calibrated": m.get("brier"),
        "threshold": m.get("threshold"),
    }


def _read_risk_distribution() -> dict[str, Any] | None:
    """Read Low / Moderate / High risk counts from the aggregated test_predictions.csv.

    The file now stores a probability histogram + summary counts (no patient rows).
    Columns: bin_lo, bin_hi, count, dataset, total_rows, n_positive, n_negative,
             risk_low, risk_moderate, risk_high, tp, fp, tn, fn
    Falls back gracefully if the file uses the old per-row format.
    """
    pred_path = settings.metrics_dir / "test_predictions.csv"
    if not pred_path.exists():
        return None
    df = pd.read_csv(pred_path)
    if df.empty:
        return None

    # New aggregated format — read the summary columns from row 0
    if "risk_low" in df.columns:
        row0 = df.iloc[0]
        low = int(row0.get("risk_low", 0) or 0)
        moderate = int(row0.get("risk_moderate", 0) or 0)
        high = int(row0.get("risk_high", 0) or 0)
        total = int(row0.get("total_rows", low + moderate + high) or low + moderate + high)
        if total == 0:
            return None
        return {
            "total": total,
            "source": "Evaluated test set predictions (isotonic calibrated)",
            "buckets": [
                {"label": "Low Risk", "key": "low", "count": low, "pct": round(low / total * 100, 1)},
                {"label": "Moderate Risk", "key": "moderate", "count": moderate, "pct": round(moderate / total * 100, 1)},
                {"label": "High Risk", "key": "high", "count": high, "pct": round(high / total * 100, 1)},
            ],
        }

    # Legacy per-row format (backward compat — not used in production)
    if "prob_calibrated" not in df.columns:
        return None
    probs = df["prob_calibrated"].astype(float)
    low = int((probs < 0.25).sum())
    moderate = int(((probs >= 0.25) & (probs < 0.50)).sum())
    high = int((probs >= 0.50).sum())
    total = len(probs)
    return {
        "total": total,
        "source": "Evaluated test set predictions (isotonic calibrated)",
        "buckets": [
            {"label": "Low Risk", "key": "low", "count": low, "pct": round(low / total * 100, 1)},
            {"label": "Moderate Risk", "key": "moderate", "count": moderate, "pct": round(moderate / total * 100, 1)},
            {"label": "High Risk", "key": "high", "count": high, "pct": round(high / total * 100, 1)},
        ],
    }


def _read_fairness_summary() -> dict[str, Any] | None:
    path = settings.metrics_dir / "fairness.csv"
    if not path.exists():
        return None
    df = pd.read_csv(path)
    if df.empty:
        return None
    groups = [
        {
            "group": str(row["group"]),
            "n": int(row["n"]),
            "pr_auc": round(float(row["pr_auc"]), 4),
            "recall": round(float(row["recall"]), 4),
            "precision": round(float(row["precision"]), 4),
        }
        for _, row in df.iterrows()
    ]
    recalls = [g["recall"] for g in groups]
    pr_aucs = [g["pr_auc"] for g in groups]
    return {
        "groups": groups,
        "recall_gap": round(max(recalls) - min(recalls), 4),
        "pr_auc_gap": round(max(pr_aucs) - min(pr_aucs), 4),
        "note": "Group metrics are descriptive only; predictions never deny or cancel care.",
    }


def _compute_drift_status(ds: dict[str, Any], selected_date: str | None) -> dict[str, Any]:
    status_payload: dict[str, Any] = {
        "model_exists": settings.model_exists,
        "reference_age_mean": AGE_REFERENCE_MEAN,
        "current_age_mean": None,
        "age_shift": None,
        "missing_pct": None,
        "alert": False,
        "status_label": "Healthy" if settings.model_exists else "Model Missing",
    }
    dq_path = settings.metrics_dir / "data_quality.json"
    if dq_path.exists():
        with open(dq_path, encoding="utf-8") as f:
            dq = json.load(f)
        status_payload["total_rows_clean"] = dq.get("total_rows_clean")
        status_payload["duplicate_rows_removed"] = dq.get("duplicate_appointment_ids", 0)

    if ds.get("available") and selected_date:
        df = ds["df"]
        sub = df[df["apt_date_str"] == selected_date]
        if not sub.empty:
            cur_age = round(float(sub["Age"].mean()), 2)
            shift = round(cur_age - AGE_REFERENCE_MEAN, 2)
            missing = round(float(sub.isna().mean().mean()) * 100, 2)
            alert = abs(shift) > 5.0
            status_payload.update({
                "compared_date": selected_date,
                "current_age_mean": cur_age,
                "age_shift": shift,
                "missing_pct": missing,
                "alert": alert,
                "status_label": "Drift Alert" if alert else "Healthy",
            })
    return status_payload


def _get_date_slice(ds: dict[str, Any], requested_date: str | None) -> tuple[str | None, pd.DataFrame]:
    dates: list[str] = ds.get("available_dates", [])
    if not dates or not ds.get("available"):
        return None, pd.DataFrame()
    selected = requested_date if requested_date in dates else dates[-1]
    df = ds["df"]
    return selected, df[df["apt_date_str"] == selected]


def _date_outcome_kpis(sub: pd.DataFrame, selected_date: str | None) -> list[dict[str, Any]]:
    if sub.empty:
        return [
            {"id": "total_appointments", "label": "Total Appointments", "value": 0, "subtitle": selected_date or "No data", "color": "blue"},
            {"id": "attended", "label": "Attended", "value": 0, "subtitle": "Showed up", "color": "green"},
            {"id": "noshows", "label": "No-Shows", "value": 0, "subtitle": "0.0% on selected date", "color": "red"},
        ]
    total = int(len(sub))
    noshows = int(sub["target"].sum())
    attended = total - noshows
    rate_pct = round(noshows / total * 100, 1) if total else 0.0
    return [
        {"id": "total_appointments", "label": "Total Appointments", "value": total, "subtitle": f"Appointments on {selected_date}", "color": "blue"},
        {"id": "attended", "label": "Attended", "value": attended, "subtitle": "Recorded attended", "color": "green"},
        {"id": "noshows", "label": "No-Shows", "value": noshows, "subtitle": f"{rate_pct}% on selected date", "color": "red"},
    ]


def _aggregate_top_shap_drivers(
    ds: dict[str, Any],
    sub: pd.DataFrame,
    selected_date: str,
) -> dict[str, Any] | None:
    if sub.empty or "prob_cal" not in sub.columns or ds.get("X_aligned") is None or ds.get("artifact") is None:
        return None

    cache_key = (ds["cache_key"], selected_date)
    if cache_key in _SHAP_CACHE:
        return {"method": "SHAP", "drivers": _SHAP_CACHE[cache_key]}

    top_rows = sub.sort_values("prob_cal", ascending=False).head(5)
    X_aligned = ds["X_aligned"]
    art = ds["artifact"]
    feature_names = ds["feature_names"]

    agg: dict[str, dict[str, Any]] = {}
    method_used = "SHAP"
    for idx in top_rows.index:
        exp = explain_prediction(X_aligned.loc[[idx]], art["model"], feature_names)
        method_used = exp.get("method", method_used)
        for item in exp.get("top_positive", []):
            feat = str(item["feature"])
            val = float(item["value"])
            entry = agg.setdefault(feat, {
                "feature": feat,
                "label": FEATURE_LABELS.get(feat, feat.replace("_", " ").title()),
                "count": 0,
                "total_shap": 0.0,
            })
            entry["count"] += 1
            entry["total_shap"] += val

    drivers = sorted(
        (
            {
                "feature": e["feature"],
                "label": e["label"],
                "count": e["count"],
                "sample_size": len(top_rows),
                "mean_shap": round(e["total_shap"] / e["count"], 4),
            }
            for e in agg.values()
        ),
        key=lambda d: (d["count"], d["mean_shap"]),
        reverse=True,
    )[:5]

    _SHAP_CACHE[cache_key] = drivers
    return {"method": method_used, "drivers": drivers}


def _recommended_action(prob: float) -> str:
    if prob >= 0.65:
        return "Follow-up call"
    if prob >= 0.40:
        return "Confirmation request"
    if prob >= 0.20:
        return "SMS reminder"
    return "Routine check"


def _load_db_appointments() -> list[dict[str, Any]]:
    try:
        engine = apt_api._apt_engine()
        with engine.connect() as conn:
            rows = conn.execute(
                select(appointments_table).order_by(
                    appointments_table.c.appointment_day.desc(),
                    appointments_table.c.id.desc(),
                )
            ).all()
            return [dict(r._mapping) for r in rows]
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not read appointments DB: %s", exc)
        return []


def _build_admin_payload(ds: dict[str, Any], selected_date: str | None) -> dict[str, Any]:
    raw_stats = ds.get("raw_stats") or {}
    model = _read_model_metrics() or {}
    risk_dist = _read_risk_distribution()
    drift = _compute_drift_status(ds, selected_date)

    users = auth_db.list_users()
    active_users = sum(1 for u in users if u.get("is_active"))

    retrain_mtime = _file_mtime(settings.model_path) or _file_mtime(settings.metrics_dir / "final_metrics.json")
    last_retrain = (
        datetime.fromtimestamp(retrain_mtime, tz=UTC).strftime("%Y-%m-%d %H:%M UTC")
        if retrain_mtime
        else "Not trained"
    )

    audit_raw = auth_db.list_audit_entries(limit=5, offset=0).get("entries", [])
    audit_events = [
        {
            "id": e.get("id"),
            "username": e.get("username") or "system",
            "action": e.get("action"),
            "outcome": e.get("outcome"),
            "timestamp": e.get("timestamp"),
        }
        for e in audit_raw
    ]

    date_min = str(raw_stats.get("date_range", {}).get("appointment_min") or "")[:10]
    date_max = str(raw_stats.get("date_range", {}).get("appointment_max") or "")[:10]
    date_span = f"{date_min} – {date_max}" if date_min and date_max else "Cleaned dataset"
    noshow_rate_pct = round(float(raw_stats.get("noshow_rate", 0)) * 100, 1) if raw_stats else None

    kpis = [
        {
            "id": "total_appointments",
            "label": "Total Appointments",
            "value": raw_stats.get("total_appointments"),
            "subtitle": date_span,
            "color": "blue",
            "to": "/dataset",
        },
        {
            "id": "unique_patients",
            "label": "Unique Patients",
            "value": raw_stats.get("unique_patients"),
            "subtitle": "Distinct patient IDs",
            "color": "purple",
            "to": "/dataset",
        },
        {
            "id": "attended",
            "label": "Attended",
            "value": raw_stats.get("show_count"),
            "subtitle": "Showed up",
            "color": "green",
        },
        {
            "id": "noshows",
            "label": "No-Shows",
            "value": raw_stats.get("noshow_count"),
            "subtitle": f"{noshow_rate_pct}% of appointments" if noshow_rate_pct is not None else "—",
            "color": "red",
        },
        {
            "id": "selected_model",
            "label": "Selected Model",
            "value": model.get("selected_model", "—"),
            "subtitle": f"{model['n_models_compared']} models compared" if model.get("n_models_compared") else "Train first",
            "color": "blue",
            "to": "/leaderboard",
        },
        {
            "id": "pr_auc",
            "label": "PR-AUC",
            "value": f"{round(float(model['pr_auc']) * 100, 1)}%" if model.get("pr_auc") is not None else "—",
            "subtitle": "Test set · primary metric",
            "color": "green",
            "to": "/performance",
        },
    ]

    insights: list[dict[str, str]] = []
    if noshow_rate_pct is not None:
        insights.append({
            "id": "noshow_rate",
            "color": "#0284C7",
            "text": f"{noshow_rate_pct}% overall no-show rate — {raw_stats.get('noshow_count', 0):,} missed appointments across the cohort",
        })
    if model.get("selected_model"):
        compared_note = f" selected from {model['n_models_compared']} candidates" if model.get("n_models_compared") else ""
        insights.append({
            "id": "best_model",
            "color": "#16A34A",
            "text": f"Champion model: {model['selected_model']}{compared_note} by validation PR-AUC",
        })
    insights.append({
        "id": "care_methodology",
        "color": "#D97706",
        "text": "CARE methodology: leakage-safe temporal patient history and isotonic probability calibration",
    })
    insights.append({
        "id": "responsible_ai",
        "color": "#8B5CF6",
        "text": f"Responsible AI: {SAFETY_NOTICE}",
    })

    return {
        "dataset": raw_stats,
        "model": model,
        "kpis": kpis,
        "risk_distribution": risk_dist,
        "model_performance": model or None,
        "insights": insights,
        "system_health": {
            "active_users": active_users,
            "last_model_retrain_date": last_retrain,
            "training_mode": model.get("mode", "N/A"),
            "drift_status": drift,
            "latest_audit_events": audit_events,
        },
    }


def _build_clinician_payload(ds: dict[str, Any], sub: pd.DataFrame, selected_date: str | None) -> dict[str, Any]:
    kpis = _date_outcome_kpis(sub, selected_date)
    risk_counts = None
    high_risk_appointments: list[dict[str, Any]] = []

    if not sub.empty and "prob_cal" in sub.columns:
        low = int((sub["prob_cal"] < 0.25).sum())
        moderate = int(((sub["prob_cal"] >= 0.25) & (sub["prob_cal"] < 0.50)).sum())
        high = int((sub["prob_cal"] >= 0.50).sum())
        risk_counts = {
            "selected_date": selected_date,
            "low": low,
            "moderate": moderate,
            "high": high,
            "total": int(len(sub)),
        }

        top_rows = sub.sort_values("prob_cal", ascending=False).head(5)
        for _, row in top_rows.iterrows():
            sched = str(row["ScheduledDay"])[:10]
            apt_day = str(row["apt_date_str"])
            prob = round(float(row["prob_cal"]), 4)
            high_risk_appointments.append({
                "appointment_id": str(int(row["AppointmentID"])),
                "patient_id": str(int(float(row["PatientId"]))),
                "age": int(row["Age"]),
                "gender": str(row["Gender"]),
                "scheduled_date": sched,
                "appointment_date": apt_day,
                "prob_noshow": prob,
                "risk_category": str(row["risk_category"]),
                "link_params": {
                    "Gender": str(row["Gender"]),
                    "Age": str(int(row["Age"])),
                    "ScheduledDay": sched,
                    "AppointmentDay": apt_day,
                    "Scholarship": str(int(row.get("Scholarship", 0))),
                    "Hipertension": str(int(row.get("Hipertension", 0))),
                    "Diabetes": str(int(row.get("Diabetes", 0))),
                    "Alcoholism": str(int(row.get("Alcoholism", 0))),
                    "Handcap": str(int(row.get("Handcap", 0))),
                },
            })

    drivers = _aggregate_top_shap_drivers(ds, sub, selected_date) if selected_date else None
    return {
        "kpis": kpis,
        "risk_counts": risk_counts,
        "high_risk_appointments": high_risk_appointments,
        "risk_drivers": drivers,
    }


def _build_coordinator_payload(sub: pd.DataFrame, selected_date: str | None) -> dict[str, Any]:
    kpis = _date_outcome_kpis(sub, selected_date)
    db_rows = _load_db_appointments()

    queue: list[dict[str, Any]] = []
    # Persisted appointments with elevated risk and no logged intervention
    for r in db_rows:
        prob = r.get("prob_noshow")
        risk = str(r.get("risk_category") or "")
        no_intervention = not r.get("intervention")
        if no_intervention and ((prob is not None and float(prob) >= 0.40) or risk in ("High", "Very High")):
            p_val = round(float(prob), 4) if prob is not None else 0.5
            queue.append({
                "appointment_id": f"APT-{r['id']}",
                "patient_id": str(r.get("patient_id") or "—"),
                "appointment_date": str(r.get("appointment_day") or "")[:10],
                "prob_noshow": p_val,
                "risk_category": risk or _risk_category(p_val),
                "recommended_action": _recommended_action(p_val),
                "intervention_status": "pending",
                "source": "appointments_db",
            })

    # Un-notified elevated-risk appointments on selected_date (SMS_received == 0)
    planned_count = 0
    done_count = 0
    pending_count = 0

    if not sub.empty and "prob_cal" in sub.columns:
        flagged = sub[sub["prob_cal"] >= 0.25].sort_values("prob_cal", ascending=False)
        unlogged = flagged[flagged["SMS_received"] == 0]
        logged_sms = flagged[flagged["SMS_received"] == 1]

        planned_count = min(50, len(unlogged))
        pending_count = max(0, len(unlogged) - planned_count)
        done_count = int(len(logged_sms)) + sum(
            1 for r in db_rows if str(r.get("status", "")).lower() in {"reminded", "completed", "attended"}
        )

        slots_left = max(0, 8 - len(queue))
        for _, row in unlogged.head(slots_left).iterrows():
            prob = round(float(row["prob_cal"]), 4)
            queue.append({
                "appointment_id": str(int(row["AppointmentID"])),
                "patient_id": str(int(float(row["PatientId"]))),
                "appointment_date": str(row["apt_date_str"]),
                "prob_noshow": prob,
                "risk_category": str(row["risk_category"]),
                "recommended_action": _recommended_action(prob),
                "intervention_status": "pending",
                "source": "selected_date_roster",
            })

    return {
        "kpis": kpis,
        "follow_up_queue": queue[:8],
        "intervention_summary": {
            "selected_date": selected_date,
            "planned": planned_count,
            "done": done_count,
            "pending": pending_count,
            "source_note": "Derived from selected-date risk flags (SMS status) and local appointment records.",
        },
        "batch_shortcut": {
            "to": "/batch",
            "label": "Open Batch Prediction",
            "description": "Score a clinic CSV roster prior to coordinator outreach",
        },
    }


def _build_front_desk_payload(sub: pd.DataFrame, selected_date: str | None) -> dict[str, Any]:
    kpis = _date_outcome_kpis(sub, selected_date)
    db_rows = _load_db_appointments()

    reminders_pending = int((sub["SMS_received"] == 0).sum()) if not sub.empty else 0
    reminders_pending += sum(1 for r in db_rows if str(r.get("status", "scheduled")).lower() == "scheduled" and not r.get("intervention"))

    high_risk_flags = int((sub["prob_cal"] >= 0.50).sum()) if (not sub.empty and "prob_cal" in sub.columns) else 0
    high_risk_flags += sum(1 for r in db_rows if str(r.get("risk_category") or "") in {"High", "Very High"})

    upcoming: list[dict[str, str]] = []
    # Include SQLite rows matching limited operational fields only (no prob_noshow, no clinical fields)
    for r in db_rows[:4]:
        upcoming.append({
            "appointment_ref": f"APT-{r['id']}",
            "display_name": str(r.get("patient_name") or r.get("patient_id") or "—"),
            "date": str(r.get("appointment_day") or "")[:10],
            "time_label": "Date-only record",
            "reminder_status": "Sent" if r.get("intervention") or str(r.get("status")) == "reminded" else "Pending",
            "risk_flag": str(r.get("risk_category") or "Standard"),
        })

    if not sub.empty:
        # Sort pending reminders first for front-desk triage without exposing probabilities
        ordered = sub.sort_values(by=["SMS_received", "AppointmentID"], ascending=[True, True]).head(max(0, 8 - len(upcoming)))
        for _, row in ordered.iterrows():
            sched_str = str(row["ScheduledDay"])
            booked_hm = sched_str[11:16] if len(sched_str) >= 16 else ""
            risk_cat = str(row.get("risk_category") or "Low")
            flag_label = "High" if risk_cat in ("High", "Very High") else ("Moderate" if risk_cat == "Moderate" else "Standard")
            upcoming.append({
                "appointment_ref": f"Appt #{int(row['AppointmentID'])}",
                "display_name": f"Patient #{str(int(float(row['PatientId'])))[-6:]}",
                "date": str(row["apt_date_str"]),
                "time_label": f"Booked {booked_hm} (date-only slot)" if booked_hm else "Date-only slot",
                "reminder_status": "Sent" if int(row["SMS_received"]) == 1 else "Pending",
                "risk_flag": flag_label,
            })

    return {
        "kpis": kpis,
        "operational_counts": {
            "selected_date": selected_date,
            "reminders_pending": reminders_pending,
            "high_risk_flags": high_risk_flags,
        },
        "upcoming_appointments": upcoming[:8],
    }


def _build_analyst_payload(ds: dict[str, Any], selected_date: str | None) -> dict[str, Any]:
    model = _read_model_metrics() or {}
    risk_dist = _read_risk_distribution()
    fairness = _read_fairness_summary()
    drift = _compute_drift_status(ds, selected_date)

    pct_fmt = lambda v: f"{round(float(v) * 100, 1)}%" if v is not None else "—"  # noqa: E731
    kpis = [
        {"id": "pr_auc", "label": "PR-AUC", "value": pct_fmt(model.get("pr_auc")), "subtitle": "Primary test metric", "color": "blue", "to": "/performance"},
        {"id": "roc_auc", "label": "ROC-AUC", "value": pct_fmt(model.get("roc_auc")), "subtitle": "Discrimination", "color": "green", "to": "/performance"},
        {"id": "recall", "label": "Recall", "value": pct_fmt(model.get("recall")), "subtitle": "No-show detection", "color": "amber", "to": "/performance"},
        {"id": "precision", "label": "Precision", "value": pct_fmt(model.get("precision")), "subtitle": "Positive predictive", "color": "purple", "to": "/performance"},
        {"id": "f1", "label": "F1-Score", "value": pct_fmt(model.get("f1")), "subtitle": "Harmonic mean", "color": "cyan", "to": "/performance"},
        {"id": "threshold", "label": "Threshold", "value": f"{model['threshold']:.2f}" if model.get("threshold") is not None else "—", "subtitle": "Cost-sensitive cutoff", "color": "blue", "to": "/performance"},
    ]

    return {
        "kpis": kpis,
        "risk_distribution": risk_dist,
        "fairness_summary": fairness,
        "drift_status": drift,
    }


def _build_viewer_payload(ds: dict[str, Any]) -> dict[str, Any]:
    raw_stats = ds.get("raw_stats") or {}
    risk_dist = _read_risk_distribution()
    noshow_rate_pct = round(float(raw_stats.get("noshow_rate", 0)) * 100, 1) if raw_stats else None

    kpis = [
        {"id": "total_appointments", "label": "Total Appointments", "value": raw_stats.get("total_appointments"), "subtitle": "Cleaned cohort", "color": "blue"},
        {"id": "attended", "label": "Attended", "value": raw_stats.get("show_count"), "subtitle": "Showed up", "color": "green"},
        {"id": "noshows", "label": "No-Shows", "value": raw_stats.get("noshow_count"), "subtitle": "Missed visits", "color": "red"},
        {"id": "noshow_rate", "label": "No-Show Rate", "value": f"{noshow_rate_pct}%" if noshow_rate_pct is not None else "—", "subtitle": "Cohort average", "color": "amber"},
    ]

    insights: list[dict[str, str]] = []
    if noshow_rate_pct is not None:
        insights.append({
            "id": "noshow_rate",
            "color": "#0284C7",
            "text": f"{noshow_rate_pct}% cohort no-show rate ({raw_stats.get('noshow_count', 0):,} of {raw_stats.get('total_appointments', 0):,} appointments).",
        })
    insights.append({
        "id": "responsible_ai",
        "color": "#8B5CF6",
        "text": SAFETY_NOTICE,
    })

    return {
        "kpis": kpis,
        "risk_distribution": risk_dist,
        "insights": insights,
    }


def build_dashboard_payload(role_str: str, requested_date: str | None = None) -> dict[str, Any]:
    """Build strictly role-filtered dashboard JSON payload using real data only."""
    try:
        role = Role(role_str)
    except ValueError as exc:
        raise ValueError(f"Unknown role: {role_str!r}") from exc

    ds = _get_scored_dataset()
    selected_date, sub = _get_date_slice(ds, requested_date)
    available_dates = ds.get("available_dates", [])

    envelope: dict[str, Any] = {
        "role": role.value,
        "selected_date": selected_date,
        "widgets": list(ROLE_DASHBOARD_WIDGETS[role]),
        "safety_notice": SAFETY_NOTICE,
    }
    if role in DATE_SELECTOR_ROLES:
        envelope["available_dates"] = available_dates
        envelope["default_date_label"] = "Latest date in dataset"

    if role == Role.ADMIN:
        envelope.update(_build_admin_payload(ds, selected_date))
    elif role == Role.CLINICIAN:
        envelope.update(_build_clinician_payload(ds, sub, selected_date))
    elif role == Role.CARE_COORDINATOR:
        envelope.update(_build_coordinator_payload(sub, selected_date))
    elif role == Role.FRONT_DESK:
        envelope.update(_build_front_desk_payload(sub, selected_date))
    elif role == Role.ANALYST:
        envelope.update(_build_analyst_payload(ds, selected_date))
    elif role == Role.VIEWER:
        envelope.update(_build_viewer_payload(ds))

    return envelope
