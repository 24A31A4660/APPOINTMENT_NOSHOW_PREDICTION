"""backend/app/api/models.py"""
from __future__ import annotations

import json
from typing import Any

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException

from backend.app.auth.dependencies import require_permission
from backend.app.auth.permissions import Permission
from backend.app.core.config import settings

router = APIRouter(tags=["models"])


@router.get("/models")
def list_models(user: dict = Depends(require_permission(Permission.MODELS_VIEW))) -> dict[str, Any]:
    path = settings.metrics_dir / "model_comparison.csv"
    if not path.exists():
        return {"status": "not_trained", "models": []}
    df = pd.read_csv(path)
    return {"models": df.to_dict(orient="records")}


@router.get("/models/metrics")
def model_metrics(user: dict = Depends(require_permission(Permission.MODELS_VIEW))) -> dict[str, Any]:
    path = settings.metrics_dir / "final_metrics.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Final metrics not found — train the model first")
    with open(path) as f:
        return json.load(f)


@router.get("/models/ablation")
def ablation_results(user: dict = Depends(require_permission(Permission.ABLATION_VIEW))) -> dict[str, Any]:
    path = settings.metrics_dir / "ablation.csv"
    if not path.exists():
        return {"status": "not_available", "data": []}
    df = pd.read_csv(path)
    return {"data": df.to_dict(orient="records")}


@router.get("/models/metadata")
def model_metadata(user: dict = Depends(require_permission(Permission.MODELS_VIEW))) -> dict[str, Any]:
    path = settings.metadata_path
    if not path.exists():
        raise HTTPException(status_code=404, detail="Training metadata not found")
    with open(path) as f:
        return json.load(f)


@router.get("/models/feature-importance")
def feature_importance(user: dict = Depends(require_permission(Permission.MODELS_VIEW))) -> dict[str, Any]:
    path = settings.metrics_dir / "feature_importance.csv"
    if not path.exists():
        return {"status": "not_available", "data": []}
    df = pd.read_csv(path)
    return {"data": df.to_dict(orient="records")}
