"""backend/app/api/fairness.py"""
from __future__ import annotations

from typing import Any

import pandas as pd
from fastapi import APIRouter, Depends

from backend.app.auth.dependencies import require_permission
from backend.app.auth.permissions import Permission
from backend.app.core.config import settings

router = APIRouter(tags=["fairness"])


@router.get("/fairness")
def fairness_report(user: dict = Depends(require_permission(Permission.FAIRNESS_VIEW))) -> dict[str, Any]:
    path = settings.metrics_dir / "fairness.csv"
    if not path.exists():
        return {"status": "not_available", "note": "Train the model to generate fairness metrics"}
    df = pd.read_csv(path)
    return {
        "data": df.to_dict(orient="records"),
        "note": (
            "Group metrics are descriptive statistics, not proof of fairness. "
            "Predictions must never be used to deny or restrict healthcare access. "
            "Human oversight is required."
        ),
    }
