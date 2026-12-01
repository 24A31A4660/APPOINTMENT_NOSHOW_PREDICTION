"""backend/app/api/explainability.py"""
from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.app.auth.dependencies import require_permission
from backend.app.auth.permissions import Permission
from backend.app.core.config import settings
from backend.app.core.model_cache import get_artifact

logger = logging.getLogger(__name__)
router = APIRouter(tags=["explainability"])


class ExplainRequest(BaseModel):
    Gender: str = Field(..., pattern="^[MF]$")
    ScheduledDay: str
    AppointmentDay: str
    Age: float = Field(..., ge=0, le=115)
    Scholarship: int = Field(0, ge=0, le=1)
    Hipertension: int = Field(0, ge=0, le=1)
    Diabetes: int = Field(0, ge=0, le=1)
    Alcoholism: int = Field(0, ge=0, le=1)
    Handcap: int = Field(0, ge=0, le=4)


@router.post("/explain")
def explain_prediction(
    req: ExplainRequest,
    user: dict = Depends(require_permission(Permission.EXPLAIN_VIEW)),
) -> dict[str, Any]:
    if not settings.model_exists:
        raise HTTPException(status_code=503, detail="Model not trained yet")
    try:
        art = get_artifact()
        from ml.explainability import explain_prediction as _explain
        from ml.feature_engineering import engineer_features
        from ml.predict import _build_input_df

        df = _build_input_df(req.model_dump())
        schema = art["feature_schema"]
        X = engineer_features(df, include_history=False, include_sms=False)

        for col in schema["feature_names"]:
            if col not in X.columns:
                X[col] = art["reference_values"].get(col, 0.0)
        X = X[schema["feature_names"]]

        explanation = _explain(X, art["model"], schema["feature_names"])
        return explanation
    except Exception as e:
        logger.exception("Explanation error")
        raise HTTPException(status_code=500, detail="Internal server error") from e


@router.get("/explain/global")
def global_importance(
    user: dict = Depends(require_permission(Permission.EXPLAIN_VIEW)),
) -> dict[str, Any]:
    import pandas as pd
    path = settings.metrics_dir / "feature_importance.csv"
    if not path.exists():
        return {"status": "not_available"}
    df = pd.read_csv(path)
    return {"data": df.to_dict(orient="records")}
