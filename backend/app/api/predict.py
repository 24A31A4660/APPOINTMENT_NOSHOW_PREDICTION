"""backend/app/api/predict.py"""
from __future__ import annotations

import io
import logging
from typing import Any

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend.app.auth.database import write_audit
from backend.app.auth.dependencies import require_permission
from backend.app.auth.permissions import Permission
from backend.app.auth.security import get_client_ip
from backend.app.core.config import settings
from backend.app.core.model_cache import get_artifact

logger = logging.getLogger(__name__)
router = APIRouter(tags=["predict"])

MAX_BATCH_ROWS = 10_000
MAX_FILE_BYTES = 10 * 1024 * 1024  # 10 MB


class PredictRequest(BaseModel):
    Gender: str = Field(..., pattern="^[MF]$")
    ScheduledDay: str
    AppointmentDay: str
    Age: float = Field(..., ge=0, le=115)
    Scholarship: int = Field(0, ge=0, le=1)
    Hipertension: int = Field(0, ge=0, le=1)
    Diabetes: int = Field(0, ge=0, le=1)
    Alcoholism: int = Field(0, ge=0, le=1)
    Handcap: int = Field(0, ge=0, le=4)
    prev_appointment_count: float | None = None
    prev_noshow_count: float | None = None
    prev_noshow_rate: float | None = None


@router.post("/predict")
def predict_single(
    req: PredictRequest,
    request: Request,
    user: dict = Depends(require_permission(Permission.PREDICT_INDIVIDUAL)),
) -> dict[str, Any]:
    if not settings.model_exists:
        raise HTTPException(status_code=503, detail="Model not trained yet — run the training pipeline")
    try:
        art = get_artifact()
        from ml.predict import predict_single as _predict
        result = _predict(req.model_dump(), artifact=art)

        write_audit(
            user.get("id"), user.get("username"), "prediction_single",
            resource="predict",
            ip_address=get_client_ip(request),
        )
        return result
    except Exception as e:
        logger.exception("Prediction error")
        raise HTTPException(status_code=500, detail="Internal server error") from e


@router.post("/predict/batch")
async def predict_batch(
    request: Request,
    file: UploadFile = File(...),
    user: dict = Depends(require_permission(Permission.PREDICT_BATCH)),
) -> StreamingResponse:
    if not settings.model_exists:
        raise HTTPException(status_code=503, detail="Model not trained yet")

    contents = await file.read()
    if len(contents) > MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail="File too large (max 10 MB)")

    try:
        df = pd.read_csv(io.BytesIO(contents))
    except Exception as e:
        raise HTTPException(status_code=400, detail="Invalid CSV file") from e

    if len(df) > MAX_BATCH_ROWS:
        raise HTTPException(status_code=400, detail=f"Too many rows (max {MAX_BATCH_ROWS})")

    required = ["Gender", "ScheduledDay", "AppointmentDay", "Age"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise HTTPException(status_code=400, detail=f"Missing columns: {missing}")

    defaults = {"Scholarship": 0, "Hipertension": 0, "Diabetes": 0, "Alcoholism": 0, "Handcap": 0}
    for col, val in defaults.items():
        if col not in df.columns:
            df[col] = val

    valid_mask = (
        df["Gender"].isin(["M", "F"]) &
        pd.to_numeric(df["Age"], errors="coerce").between(0, 115)
    )
    df_valid = df[valid_mask].copy()

    if df_valid.empty:
        raise HTTPException(status_code=400, detail="No valid rows in input file")

    try:
        art = get_artifact()
        from ml.predict import predict_batch as _batch
        result_df = _batch(df_valid, artifact=art)
    except Exception as e:
        logger.exception("Batch prediction error")
        raise HTTPException(status_code=500, detail="Internal server error") from e

    write_audit(
        user.get("id"), user.get("username"), "prediction_batch",
        resource="predict",
        detail=f"rows={len(df_valid)}",
        ip_address=get_client_ip(request),
    )

    output = io.StringIO()
    result_df.to_csv(output, index=False)
    output.seek(0)

    return StreamingResponse(
        io.BytesIO(output.getvalue().encode()),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=batch_predictions.csv"},
    )


@router.get("/predict/template")
def download_template(user: dict = Depends(require_permission(Permission.PREDICT_BATCH))) -> StreamingResponse:
    template = pd.DataFrame([{
        "PatientId": "12345", "Gender": "F", "ScheduledDay": "2016-04-29T08:00:00Z",
        "AppointmentDay": "2016-05-03", "Age": 35, "Scholarship": 0,
        "Hipertension": 0, "Diabetes": 0, "Alcoholism": 0, "Handcap": 0,
    }])
    output = io.StringIO()
    template.to_csv(output, index=False)
    output.seek(0)
    return StreamingResponse(
        io.BytesIO(output.getvalue().encode()),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=prediction_template.csv"},
    )
