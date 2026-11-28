"""backend/app/api/health.py"""
from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from backend.app.core.config import settings
from backend.app.core.model_cache import is_model_loaded

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: str
    model_loaded: bool
    model_exists: bool
    version: str


@router.get("/health", response_model=HealthResponse)
def health_check():
    return HealthResponse(
        status="ok",
        model_loaded=is_model_loaded(),
        model_exists=settings.model_exists,
        version="1.0.0",
    )
