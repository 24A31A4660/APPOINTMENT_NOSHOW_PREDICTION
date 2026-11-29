"""
scripts/generate_dataset_summary.py
====================================
Generate ``reports/metrics/dataset_summary.json`` from the raw Kaggle CSV.

The output contains **aggregated counts and rates only** — no patient rows,
no appointment IDs, no PatientId values.  It is safe to commit.

Usage
-----
    python -m scripts.generate_dataset_summary
    # or with a custom CSV path:
    python -m scripts.generate_dataset_summary --csv data/raw/KaggleV2-May-2016.csv

The script is idempotent: re-running it overwrites the previous file with a
fresh timestamp.

Output location
---------------
    reports/metrics/dataset_summary.json

Fields
------
total_appointments       int   — rows in the cleaned CSV
unique_patients          int   — distinct PatientId values (count only)
noshow_count / show_count
noshow_rate              float — cohort average (0–1)
date_range               dict  — min/max appointment date strings (YYYY-MM-DD)
age_stats                dict  — mean, median, min, max, 7-bucket distribution
gender_distribution      dict  — {"F": N, "M": N}
weekday_appointment_counts  dict
waiting_days             dict  — mean, median, p25, p75
noshow_by_condition      dict  — per binary condition (scholarship, SMS, etc.)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))


def _generate(csv_path: Path) -> dict:
    try:
        import pandas as pd  # noqa: PLC0415
    except ImportError:
        print("pandas is required. Install with: pip install pandas", file=sys.stderr)
        sys.exit(1)

    if not csv_path.exists():
        print(f"ERROR: CSV not found at {csv_path}", file=sys.stderr)
        print("Download it from https://www.kaggle.com/datasets/joniarroba/noshowappointments", file=sys.stderr)
        sys.exit(1)

    df = pd.read_csv(csv_path, low_memory=False)
    df.columns = df.columns.str.strip()
    noshow = df["No-show"].map({"Yes": 1, "No": 0}).fillna(0).astype(int)
    df["_ns"] = noshow

    # Age groups
    age_bins = [0, 10, 18, 30, 45, 60, 80, 120]
    age_labels = ["0-9", "10-17", "18-29", "30-44", "45-59", "60-79", "80+"]
    df["age_group"] = pd.cut(df["Age"], bins=age_bins, labels=age_labels, right=False)
    age_dist = {str(k): int(v) for k, v in df.groupby("age_group", observed=True).size().items()}

    # Weekday counts
    df["apt_day_dt"] = pd.to_datetime(df["AppointmentDay"], errors="coerce")
    df["sched_dt"] = pd.to_datetime(df["ScheduledDay"], errors="coerce")
    df["weekday"] = df["apt_day_dt"].dt.day_name()
    weekday_dist = {str(k): int(v) for k, v in df.groupby("weekday", observed=True).size().items()}

    # Waiting days
    df["waiting_days"] = (df["apt_day_dt"] - df["sched_dt"]).dt.days.clip(lower=0)

    # No-show rate by binary condition — only counts, no IDs
    conditions = ["Scholarship", "Hipertension", "Diabetes", "Alcoholism", "Handcap", "SMS_received"]
    noshow_by_cond: dict = {}
    for col in conditions:
        if col in df.columns:
            col_int = df[col].astype(int)
            rates = df.groupby(col_int)["_ns"].mean().round(5)
            counts = df.groupby(col_int)["_ns"].count()
            noshow_by_cond[col] = {
                "noshow_rate": {str(k): round(float(v), 5) for k, v in rates.items()},
                "count": {str(k): int(v) for k, v in counts.items()},
            }

    gender_dist = (
        {str(k): int(v) for k, v in df["Gender"].value_counts().items()}
        if "Gender" in df.columns
        else {}
    )

    return {
        "generated_at": pd.Timestamp.now("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "Kaggle Medical Appointment No Shows (KaggleV2-May-2016.csv)",
        "licence": "CC0 Public Domain — aggregates only, no patient rows committed",
        "total_appointments": int(len(df)),
        "unique_patients": int(df["PatientId"].nunique()) if "PatientId" in df.columns else None,
        "noshow_count": int(noshow.sum()),
        "show_count": int((1 - noshow).sum()),
        "noshow_rate": round(float(noshow.mean()), 6),
        "date_range": {
            "appointment_min": str(df["AppointmentDay"].min())[:10],
            "appointment_max": str(df["AppointmentDay"].max())[:10],
        },
        "age_stats": {
            "mean": round(float(df["Age"].mean()), 2),
            "median": float(df["Age"].median()),
            "min": int(df["Age"].min()),
            "max": int(df["Age"].max()),
            "distribution_by_group": age_dist,
        },
        "gender_distribution": gender_dist,
        "weekday_appointment_counts": weekday_dist,
        "waiting_days": {
            "mean": round(float(df["waiting_days"].mean()), 2),
            "median": float(df["waiting_days"].median()),
            "p25": float(df["waiting_days"].quantile(0.25)),
            "p75": float(df["waiting_days"].quantile(0.75)),
        },
        "noshow_by_condition": noshow_by_cond,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate dataset_summary.json from raw CSV.")
    parser.add_argument(
        "--csv",
        type=Path,
        default=PROJECT_ROOT / "data" / "raw" / "KaggleV2-May-2016.csv",
        help="Path to the Kaggle CSV file.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=PROJECT_ROOT / "reports" / "metrics" / "dataset_summary.json",
        help="Output path for dataset_summary.json.",
    )
    args = parser.parse_args()

    print(f"Reading CSV: {args.csv}")
    summary = _generate(args.csv)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Written {args.out} ({args.out.stat().st_size} bytes)")
    print(f"  total_appointments : {summary['total_appointments']:,}")
    print(f"  noshow_rate        : {summary['noshow_rate']:.4%}")


if __name__ == "__main__":
    main()
