"""
ml/predict.py
Single-row and batch prediction using trained CARE artifacts.
"""
from __future__ import annotations

import logging

import joblib
import pandas as pd

from ml.feature_engineering import engineer_features

logger = logging.getLogger(__name__)

_ARTIFACT: dict | None = None
_ARTIFACT_PATH: str = "models/artifacts/care_model.joblib"


def load_artifact(path: str = _ARTIFACT_PATH) -> dict:
    global _ARTIFACT, _ARTIFACT_PATH
    if _ARTIFACT is None or path != _ARTIFACT_PATH:
        logger.info("Loading model artifact from %s", path)
        _ARTIFACT = joblib.load(path)
        _ARTIFACT_PATH = path
    return _ARTIFACT


def predict_single(input_row: dict, artifact: dict | None = None) -> dict:
    """
    Predict no-show probability for a single appointment input.
    
    input_row keys: Age, Gender, ScheduledDay (ISO), AppointmentDay (ISO),
                    Scholarship, Hipertension, Diabetes, Alcoholism, Handcap,
                    [optional patient history fields]
    Returns dict with probability, risk_category, threshold, intervention.
    """
    art = artifact or load_artifact()
    schema = art["feature_schema"]

    # Build a minimal DataFrame that engineer_features can handle
    df = _build_input_df(input_row)

    # Feature engineering (history disabled for real-time single prediction)
    X = engineer_features(df, include_history=False, include_sms=False)

    # If patient history fields are provided, inject them directly
    for hist_col in schema.get("history_features", []):
        if input_row.get(hist_col) is not None:
            X[hist_col] = float(input_row[hist_col])
        elif hist_col not in X.columns:
            X[hist_col] = art["reference_values"].get(hist_col, 0.0)

    # Align columns to trained schema
    expected = schema["feature_names"]
    for col in expected:
        if col not in X.columns:
            X[col] = art["reference_values"].get(col, 0.0)
    X = X[expected]

    model = art["model"]
    calibrator = art["calibrator"]
    threshold = art["optimal_threshold"]

    prob_raw = float(model.predict_proba(X)[:, 1][0])
    prob_cal = float(calibrator.predict([prob_raw])[0])
    risk_cat = _risk_category(prob_cal)
    intervention = _intervention(prob_cal, threshold)

    return {
        "prob_raw": round(prob_raw, 4),
        "prob_calibrated": round(prob_cal, 4),
        "risk_category": risk_cat,
        "predicted_noshow": bool(prob_cal >= threshold),
        "threshold": round(threshold, 4),
        "intervention": intervention,
        "model": art["winner_name"],
    }


def predict_batch(df_input: pd.DataFrame, artifact: dict | None = None) -> pd.DataFrame:
    """Predict for a batch DataFrame. Returns df with prediction columns appended."""
    art = artifact or load_artifact()
    schema = art["feature_schema"]
    threshold = art["optimal_threshold"]
    model = art["model"]
    calibrator = art["calibrator"]

    df = df_input.copy()
    # Normalize date columns
    df["ScheduledDay"] = pd.to_datetime(df["ScheduledDay"], utc=True, errors="coerce")
    df["AppointmentDay"] = pd.to_datetime(df["AppointmentDay"], utc=True, errors="coerce")
    df["AppointmentDate"] = df["AppointmentDay"].dt.normalize()
    df["target"] = 0  # placeholder

    # Sort by date for history
    df = df.sort_values("AppointmentDate").reset_index(drop=True)
    X = engineer_features(df, include_history=False, include_sms=False)

    expected = schema["feature_names"]
    for col in expected:
        if col not in X.columns:
            X[col] = art["reference_values"].get(col, 0.0)
    X = X[expected]

    probs_raw = model.predict_proba(X)[:, 1]
    probs_cal = calibrator.predict(probs_raw)

    result = df_input.copy()
    result["prob_calibrated"] = probs_cal
    result["risk_category"] = [_risk_category(p) for p in probs_cal]
    result["predicted_noshow"] = (probs_cal >= threshold).astype(int)
    result["intervention"] = [_intervention(p, threshold) for p in probs_cal]
    return result


def _build_input_df(row: dict) -> pd.DataFrame:
    required = {
        "PatientId": row.get("PatientId", "NEW"),
        "AppointmentID": row.get("AppointmentID", "0"),
        "Gender": row.get("Gender", "F"),
        "ScheduledDay": row["ScheduledDay"],
        "AppointmentDay": row["AppointmentDay"],
        "Age": row.get("Age", 30),
        "Scholarship": int(row.get("Scholarship", 0)),
        "Hipertension": int(row.get("Hipertension", 0)),
        "Diabetes": int(row.get("Diabetes", 0)),
        "Alcoholism": int(row.get("Alcoholism", 0)),
        "Handcap": int(row.get("Handcap", 0)),
        "SMS_received": int(row.get("SMS_received", 0)),
        "No-show": "No",
        "target": 0,
    }
    df = pd.DataFrame([required])
    df["ScheduledDay"] = pd.to_datetime(df["ScheduledDay"], utc=True, errors="coerce")
    df["AppointmentDay"] = pd.to_datetime(df["AppointmentDay"], utc=True, errors="coerce")
    df["AppointmentDate"] = df["AppointmentDay"].dt.normalize()
    return df


def _risk_category(prob: float) -> str:
    if prob < 0.25:
        return "Low"
    elif prob < 0.50:
        return "Moderate"
    elif prob < 0.75:
        return "High"
    else:
        return "Very High"


def _intervention(prob: float, threshold: float) -> str:
    if prob >= threshold:
        if prob >= 0.75:
            return "Follow-up call recommended"
        else:
            return "Appointment confirmation request"
    elif prob >= 0.25:
        return "Routine reminder"
    else:
        return "No special action needed"
