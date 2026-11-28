"""backend/app/api/dashboard.py — Role-filtered Dashboard API."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.app.auth.dependencies import require_permission
from backend.app.auth.permissions import Permission
from backend.app.services.dashboard_service import build_dashboard_payload

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard")
def get_dashboard(
    date: str | None = Query(default=None, description="Optional YYYY-MM-DD appointment date filter"),
    user: dict = Depends(require_permission(Permission.DASHBOARD_VIEW)),
) -> dict[str, Any]:
    try:
        return build_dashboard_payload(str(user.get("role", "")), requested_date=date)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
