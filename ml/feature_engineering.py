"""
ml/feature_engineering.py
Leakage-safe temporal feature engineering for appointment no-show prediction.
CARE Framework — prediction timestamp is defined as the moment of scheduling.
"""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# Base features available at scheduling time (no leakage)
STATIC_FEATURES = [
    "Age", "Gender_encoded", "Scholarship", "Hipertension",
    "Diabetes", "Alcoholism", "Handcap",
]

APPOINTMENT_FEATURES = [
    "waiting_days", "appointment_weekday", "appointment_month",
    "scheduling_weekday", "scheduling_hour", "is_same_day", "is_weekend",
    "age_group",
]

HISTORY_FEATURES = [
    "prev_appointment_count", "prev_noshow_count", "prev_noshow_rate",
    "prev_attendance_rate", "consecutive_prev_noshows", "is_new_patient",
    "days_since_last_appointment", "patient_appointment_frequency",
    "ewm_noshow_rate", "recent_noshow_rate",
]

DERIVED_FEATURES = ["chronic_count"]

ALL_FEATURES = STATIC_FEATURES + APPOINTMENT_FEATURES + DERIVED_FEATURES

FEATURE_SCHEMA_VERSION = "1.0"


def engineer_features(
    df: pd.DataFrame,
    include_history: bool = True,
    include_sms: bool = False,
) -> pd.DataFrame:
    """
    Build the full feature matrix from cleaned appointment data.
    
    Args:
        df: Cleaned DataFrame from preprocessing.load_and_validate.
        include_history: Include leakage-safe patient history features.
        include_sms: Include SMS_received (only valid when known at prediction time).
    
    Returns:
        Feature DataFrame, same row order as input.
    """
    out = pd.DataFrame(index=df.index)

    # --- Static patient features ---
    out["Age"] = df["Age"].astype(float)
    out["Gender_encoded"] = (df["Gender"] == "F").astype(int)
    out["Scholarship"] = df["Scholarship"].astype(int)
    out["Hipertension"] = df["Hipertension"].astype(int)
    out["Diabetes"] = df["Diabetes"].astype(int)
    out["Alcoholism"] = df["Alcoholism"].astype(int)
    out["Handcap"] = df["Handcap"].astype(int)

    # --- Derived static ---
    out["chronic_count"] = (
        df["Hipertension"] + df["Diabetes"] + df["Alcoholism"]
    ).astype(int)

    # --- Age group (ordinal encoding) ---
    age = df["Age"]
    out["age_group"] = pd.cut(
        age,
        bins=[-1, 12, 18, 35, 50, 65, 80, 115],
        labels=[0, 1, 2, 3, 4, 5, 6],
    ).astype(int)

    # --- Appointment scheduling features ---
    sched = df["ScheduledDay"]
    appt = df["AppointmentDate"]

    out["waiting_days"] = (appt - sched.dt.normalize()).dt.days.clip(lower=0).astype(float)
    out["appointment_weekday"] = appt.dt.day_of_week.astype(int)
    out["appointment_month"] = appt.dt.month.astype(int)
    out["scheduling_weekday"] = sched.dt.day_of_week.astype(int)
    out["scheduling_hour"] = sched.dt.hour.astype(int)
    out["is_same_day"] = (out["waiting_days"] == 0).astype(int)
    out["is_weekend"] = (out["appointment_weekday"] >= 5).astype(int)

    if include_sms:
        out["SMS_received"] = df["SMS_received"].astype(int)

    # --- Leakage-safe patient history features ---
    if include_history:
        hist = _build_patient_history(df)
        for col in hist.columns:
            out[col] = hist[col].values

    return out


def _build_patient_history(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute patient-level historical features using ONLY past appointments.
    
    For each appointment, only uses appointments scheduled strictly before it,
    ordered by AppointmentDate to prevent temporal leakage.
    
    Critical: df must already be sorted chronologically by AppointmentDate.
    """
    df = df.reset_index(drop=True)
    patient_col = "PatientId"
    target_col = "target"
    date_col = "AppointmentDate"

    n = len(df)
    prev_count = np.zeros(n, dtype=float)
    prev_noshow = np.zeros(n, dtype=float)
    consec_noshow = np.zeros(n, dtype=float)
    is_new = np.ones(n, dtype=float)
    days_since = np.full(n, -1.0)
    frequency = np.zeros(n, dtype=float)
    ewm_rate = np.full(n, np.nan)
    recent_noshow = np.full(n, np.nan)
    EWMA_ALPHA = 0.3
    RECENT_K = 3
    NEW_PATIENT_FILL_RATE = 0.20  # Base rate prior for new patients

    # Build cumulative per-patient history
    history: dict = {}  # patient_id -> list of (date, target)

    for i, row in df.iterrows():
        pid = row[patient_col]
        adate = row[date_col]
        past = history.get(pid, [])

        if past:
            is_new[i] = 0
            past_targets = [t for _, t in past]
            pc = len(past_targets)
            pn = sum(past_targets)
            prev_count[i] = pc
            prev_noshow[i] = pn

            # Consecutive no-shows from most recent
            consec = 0
            for _, t in reversed(past):
                if t == 1:
                    consec += 1
                else:
                    break
            consec_noshow[i] = consec

            # Days since last appointment
            last_date = past[-1][0]
            days_since[i] = (adate - last_date).days

            # Patient frequency: avg appointments per 30 days over history window
            if len(past) >= 2:
                total_days = max(1, (adate - past[0][0]).days)
                frequency[i] = len(past) / (total_days / 30.0)

            # EWMA of no-show rate
            ewma = NEW_PATIENT_FILL_RATE
            for _, t in past:
                ewma = EWMA_ALPHA * t + (1 - EWMA_ALPHA) * ewma
            ewm_rate[i] = ewma

            # Recent k no-show rate
            recent = [t for _, t in past[-RECENT_K:]]
            recent_noshow[i] = np.mean(recent)
        else:
            ewm_rate[i] = NEW_PATIENT_FILL_RATE
            recent_noshow[i] = NEW_PATIENT_FILL_RATE

        # Update history
        if pid not in history:
            history[pid] = []
        history[pid].append((adate, row[target_col]))

    noshow_rate = np.where(
        prev_count > 0,
        np.divide(prev_noshow, prev_count, out=np.full_like(prev_noshow, NEW_PATIENT_FILL_RATE), where=prev_count > 0),
        NEW_PATIENT_FILL_RATE,
    )
    attendance_rate = 1.0 - noshow_rate
    days_since_clipped = np.where(days_since < 0, -1, days_since)

    return pd.DataFrame({
        "prev_appointment_count": prev_count,
        "prev_noshow_count": prev_noshow,
        "prev_noshow_rate": noshow_rate,
        "prev_attendance_rate": attendance_rate,
        "consecutive_prev_noshows": consec_noshow,
        "is_new_patient": is_new,
        "days_since_last_appointment": days_since_clipped,
        "patient_appointment_frequency": frequency,
        "ewm_noshow_rate": ewm_rate,
        "recent_noshow_rate": recent_noshow,
    }, index=df.index)


def get_feature_names(include_history: bool = True, include_sms: bool = False) -> list[str]:
    """Return ordered feature column names for the given configuration."""
    names = ALL_FEATURES.copy()
    if include_history:
        names += HISTORY_FEATURES
    if include_sms:
        names += ["SMS_received"]
    return names


def get_feature_schema(include_history: bool = True, include_sms: bool = False) -> dict:
    """Return feature schema metadata for artifact storage."""
    return {
        "version": FEATURE_SCHEMA_VERSION,
        "include_history": include_history,
        "include_sms": include_sms,
        "feature_names": get_feature_names(include_history, include_sms),
        "static_features": STATIC_FEATURES,
        "appointment_features": APPOINTMENT_FEATURES,
        "history_features": HISTORY_FEATURES if include_history else [],
        "derived_features": DERIVED_FEATURES,
    }
