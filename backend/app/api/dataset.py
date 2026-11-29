"""backend/app/api/dataset.py"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import APIRouter, Depends

from backend.app.auth.dependencies import require_permission
from backend.app.auth.permissions import Permission
from backend.app.core.config import settings

router = APIRouter(tags=["dataset"])


def _read_precomputed_summary() -> dict[str, Any]:
    """Load committed precomputed aggregates (no patient rows) when CSV is absent."""
    merged: dict[str, Any] = {}
    dq_path = settings.metrics_dir / "data_quality.json"
    summary_path = settings.metrics_dir / "dataset_summary.json"
    for p in (summary_path, dq_path):
        if p.exists():
            with open(p, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                merged.update(data)
    if merged:
        merged["source_mode"] = "precomputed_summary"
    return merged


@router.get("/dataset/summary")
def dataset_summary(user: dict = Depends(require_permission(Permission.DATASET_VIEW))) -> dict[str, Any]:
    csv_path = settings.RAW_CSV
    if not Path(csv_path).exists():
        precomputed = _read_precomputed_summary()
        if precomputed:
            return precomputed
        return {"error": "Dataset not found", "path": csv_path, "status": "not_processed"}

    df = pd.read_csv(csv_path)
    df.columns = df.columns.str.strip()
    target = "No-show"
    if target not in df.columns:
        return {"error": f"Target column '{target}' not found"}

    noshow = df[target].map({"Yes": 1, "No": 0, 1: 1, 0: 0}).fillna(0).astype(int)

    summary: dict[str, Any] = _read_precomputed_summary()
    summary.update({
        "rows": len(df),
        "columns": len(df.columns),
        "column_names": list(df.columns),
        "dtypes": {c: str(df[c].dtype) for c in df.columns},
        "missing": {c: int(df[c].isna().sum()) for c in df.columns},
        "noshow_rate": round(float(noshow.mean()), 6),
        "class_distribution": {"Show": int((1 - noshow).sum()), "No-Show": int(noshow.sum())},
    })

    # Aggregate statistics only (no patient-level data)
    if "Age" in df.columns:
        summary["age_stats"] = {
            "mean": round(float(df["Age"].mean()), 2),
            "median": float(df["Age"].median()),
            "min": int(df["Age"].min()),
            "max": int(df["Age"].max()),
        }
    if "Gender" in df.columns:
        summary["gender_distribution"] = df["Gender"].value_counts().to_dict()
    if "Neighbourhood" in df.columns:
        summary["neighbourhood_count"] = int(df["Neighbourhood"].nunique())

    return summary
