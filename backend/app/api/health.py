"""backend/app/api/health.py"""
from __future__ import annotations

from fastapi import APIRouter, Response, status
from pydantic import BaseModel

from backend.app.auth import database as auth_db
from backend.app.core.config import settings
from backend.app.core.db import check_db_connection
from backend.app.core.model_cache import is_model_loaded

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: str
    db: str
    model_loaded: bool
    model_exists: bool
    version: str


@router.get("/health", response_model=HealthResponse)
def health_check(response: Response) -> HealthResponse:
    db_ok = check_db_connection(auth_db.AUTH_DB_PATH)
    if not db_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        db="ok" if db_ok else "error",
        model_loaded=is_model_loaded(),
        model_exists=settings.model_exists,
        version="1.0.0",
    )
