"""backend/app/api/audit_log.py — Audit log viewing (admin only)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from backend.app.auth.database import list_audit_entries
from backend.app.auth.dependencies import require_permission
from backend.app.auth.permissions import Permission

router = APIRouter(tags=["audit"])


@router.get("/audit")
def get_audit_log(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    user: dict = Depends(require_permission(Permission.ADMIN_AUDIT)),
) -> dict[str, Any]:
    return list_audit_entries(limit=limit, offset=offset)
