"""
ml/preprocessing.py
Dataset loading, validation, cleaning and chronological splitting.
CARE Framework — Calibrated Appointment Risk and Explainability.
"""
from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = {
    "PatientId", "AppointmentID", "Gender", "ScheduledDay",
    "AppointmentDay", "Age", "Neighbourhood", "Scholarship",
    "Hipertension", "Diabetes", "Alcoholism", "Handcap", "SMS_received", "No-show",
}

BINARY_FLAGS = ["Scholarship", "Hipertension", "Diabetes", "Alcoholism", "SMS_received"]
GENDER_VALUES = {"M", "F"}


def load_and_validate(path: str | Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load the raw Kaggle CSV and return cleaned DataFrame + quality report."""
    path = Path(path)
    logger.info("Loading dataset from %s", path)

    raw = pd.read_csv(path, low_memory=False)
    report: dict[str, Any] = {}

    # --- Schema validation ---
    missing_cols = REQUIRED_COLUMNS - set(raw.columns)
    if missing_cols:
        raise ValueError(f"Missing required columns: {missing_cols}")
    report["total_rows_raw"] = len(raw)

    # --- Duplicates ---
    n_dup = raw.duplicated(subset=["AppointmentID"]).sum()
    report["duplicate_appointment_ids"] = int(n_dup)
    df = raw.drop_duplicates(subset=["AppointmentID"]).copy()

    # --- Target encoding ---
    valid_target = df["No-show"].isin(["Yes", "No"])
    report["invalid_target_rows"] = int((~valid_target).sum())
    df = df[valid_target].copy()
    df["target"] = (df["No-show"] == "Yes").astype(int)

    # --- Date parsing ---
    df["ScheduledDay"] = pd.to_datetime(df["ScheduledDay"], utc=True, errors="coerce")
    df["AppointmentDay"] = pd.to_datetime(df["AppointmentDay"], utc=True, errors="coerce")
    n_bad_dates = df["ScheduledDay"].isna().sum() + df["AppointmentDay"].isna().sum()
    report["unparseable_date_rows"] = int(n_bad_dates)
    df = df.dropna(subset=["ScheduledDay", "AppointmentDay"])

    # Normalize appointment day to midnight UTC
    df["AppointmentDate"] = df["AppointmentDay"].dt.normalize()
    df["ScheduledDate"] = df["ScheduledDay"].dt.normalize()

    # --- Invalid appointment order ---
    n_retrograde = (df["AppointmentDate"] < df["ScheduledDate"]).sum()
    report["retrograde_date_rows"] = int(n_retrograde)
    df = df[df["AppointmentDate"] >= df["ScheduledDate"]].copy()

    # --- Age validation ---
    df["Age"] = pd.to_numeric(df["Age"], errors="coerce")
    n_bad_age = (~df["Age"].between(0, 115)).sum()
    report["invalid_age_rows"] = int(n_bad_age)
    df = df[df["Age"].between(0, 115)].copy()

    # --- Gender validation ---
    n_bad_gender = (~df["Gender"].isin(GENDER_VALUES)).sum()
    report["invalid_gender_rows"] = int(n_bad_gender)
    df = df[df["Gender"].isin(GENDER_VALUES)].copy()

    # --- Binary flag validation ---
    for col in BINARY_FLAGS:
        df[col] = pd.to_numeric(df[col], errors="coerce")
        n_bad = (~df[col].isin([0, 1])).sum()
        report[f"invalid_{col.lower()}_rows"] = int(n_bad)
    df = df.dropna(subset=BINARY_FLAGS)
    for col in BINARY_FLAGS:
        df[col] = df[col].astype(int)

    # --- Handcap validation ---
    df["Handcap"] = pd.to_numeric(df["Handcap"], errors="coerce")
    n_bad_hc = (~df["Handcap"].isin([0, 1, 2, 3, 4])).sum()
    report["invalid_handcap_rows"] = int(n_bad_hc)
    df = df[df["Handcap"].isin([0, 1, 2, 3, 4])].copy()
    df["Handcap"] = df["Handcap"].astype(int)

    # --- Sort chronologically ---
    df = df.sort_values(["AppointmentDate", "ScheduledDay"]).reset_index(drop=True)

    # --- Summary stats ---
    report["total_rows_clean"] = len(df)
    report["unique_patients"] = int(df["PatientId"].nunique())
    report["unique_appointments"] = int(df["AppointmentID"].nunique())
    report["noshow_count"] = int(df["target"].sum())
    report["show_count"] = int((df["target"] == 0).sum())
    report["noshow_rate"] = float(df["target"].mean())
    report["missing_values"] = df.isnull().sum().to_dict()
    report["date_range"] = {
        "scheduled_min": str(df["ScheduledDay"].min()),
        "scheduled_max": str(df["ScheduledDay"].max()),
        "appointment_min": str(df["AppointmentDate"].min()),
        "appointment_max": str(df["AppointmentDate"].max()),
    }

    # --- Dataset fingerprint ---
    h = hashlib.sha256(pd.util.hash_pandas_object(df, index=False).values.tobytes()).hexdigest()
    report["dataset_fingerprint"] = h
    report["fingerprint_columns"] = list(df.columns)

    logger.info(
        "Dataset loaded: %d rows, noshow_rate=%.3f, fingerprint=%s",
        len(df), report["noshow_rate"], h[:12],
    )
    return df, report


def chronological_split(
    df: pd.DataFrame,
    quantiles: tuple[float, float, float, float] = (0.0, 0.55, 0.70, 0.85),
) -> dict[str, np.ndarray]:
    """
    Split by unique appointment dates into train/val/calibration/test sets.
    Returns dict of index arrays.
    """
    dates = pd.DatetimeIndex(df["AppointmentDate"].unique()).sort_values()
    n = len(dates)
    q_train, q_val, q_cal, q_test = quantiles

    cutoffs = [dates[min(int(n * q), n - 1)] for q in [q_train, q_val, q_cal, q_test]]
    d_start, d_val_start, d_cal_start, d_test_start = cutoffs

    masks = {
        "train": (df["AppointmentDate"] >= d_start) & (df["AppointmentDate"] < d_val_start),
        "val": (df["AppointmentDate"] >= d_val_start) & (df["AppointmentDate"] < d_cal_start),
        "cal": (df["AppointmentDate"] >= d_cal_start) & (df["AppointmentDate"] < d_test_start),
        "test": df["AppointmentDate"] >= d_test_start,
    }

    splits = {k: np.flatnonzero(v.values) for k, v in masks.items()}

    for name, idx in splits.items():
        if len(idx) == 0:
            raise ValueError(f"Empty {name} split — check quantile boundaries")
        y = df["target"].iloc[idx].values
        if len(np.unique(y)) < 2:
            raise ValueError(f"Split '{name}' has only one class — cannot evaluate")
        logger.info("Split %s: %d rows, noshow=%.3f", name, len(idx), y.mean())

    return splits


def save_quality_report(report: dict[str, Any], path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(report, f, indent=2, default=str)
    logger.info("Quality report saved to %s", path)
