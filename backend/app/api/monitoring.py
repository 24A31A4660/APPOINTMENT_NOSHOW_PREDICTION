"""backend/app/api/monitoring.py"""
from __future__ import annotations

import io
import logging
from typing import Any

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from backend.app.auth.dependencies import require_permission
from backend.app.auth.permissions import Permission
from backend.app.core.config import settings

logger = logging.getLogger(__name__)
router = APIRouter(tags=["monitoring"])


@router.get("/monitoring/status")
def monitoring_status(user: dict = Depends(require_permission(Permission.MONITORING_VIEW))) -> dict[str, Any]:
    result: dict[str, Any] = {
        "model_exists": settings.model_exists,
        "model_path": str(settings.model_path),
    }
    metrics_path = settings.metrics_dir / "final_metrics.json"
    if metrics_path.exists():
        import json
        with open(metrics_path) as f:
            m = json.load(f)
        result["current_model"] = m.get("model", "unknown")
        result["mode"] = m.get("mode", "unknown")
        result["pr_auc"] = m.get("pr_auc")
        result["brier"] = m.get("brier")
    dq_path = settings.metrics_dir / "data_quality.json"
    if dq_path.exists():
        import json
        with open(dq_path) as f:
            result["data_quality"] = json.load(f)
    return result


@router.post("/monitoring/drift")
async def check_drift(
    file: UploadFile = File(...),
    user: dict = Depends(require_permission(Permission.MONITORING_VIEW)),
) -> dict[str, Any]:
    contents = await file.read()
    try:
        df = pd.read_csv(io.BytesIO(contents))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid CSV: {e}") from e

    result: dict[str, Any] = {
        "rows": len(df),
        "columns": list(df.columns),
        "missing_pct": {c: round(float(df[c].isna().mean()) * 100, 2) for c in df.columns},
    }

    if "Age" in df.columns:
        ref_mean = 37.09  # approximate reference from training data
        new_mean = float(df["Age"].mean())
        result["age_drift"] = {
            "reference_mean": ref_mean,
            "new_mean": round(new_mean, 2),
            "shift": round(new_mean - ref_mean, 2),
            "alert": abs(new_mean - ref_mean) > 5,
        }

    return {"drift_report": result}
