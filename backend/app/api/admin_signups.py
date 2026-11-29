"""
backend/app/api/admin_signups.py — Admin approval, rejection, and account status controls.

Requires Permission.USERS_APPROVE (`users:approve`, admin-only).
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field

from backend.app.auth.database import (
    ACCOUNT_STATUSES,
    approve_signup,
    get_user_by_id,
    list_signups,
    reject_signup,
    set_user_status,
    write_audit,
)
from backend.app.auth.dependencies import require_permission
from backend.app.auth.permissions import Permission, Role
from backend.app.auth.security import get_client_ip

router = APIRouter(tags=["admin-signups"])


class ApproveSignupRequest(BaseModel):
    role: str = Field(...)


class RejectSignupRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=300)


@router.get("/admin/signups")
def list_signups_endpoint(
    status_filter: str | None = Query(default=None, alias="status"),
    user: dict = Depends(require_permission(Permission.USERS_APPROVE)),
) -> dict[str, Any]:
    if status_filter is not None and status_filter not in ACCOUNT_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status filter. Must be one of: {sorted(ACCOUNT_STATUSES)}",
        )
    rows = list_signups(status_filter=status_filter)
    pending_count = sum(1 for r in list_signups(status_filter="pending")) if status_filter != "pending" else len(rows)
    return {"signups": rows, "pending_count": pending_count}


@router.post("/admin/signups/{user_id}/approve")
def approve_signup_endpoint(
    user_id: int,
    req: ApproveSignupRequest,
    request: Request,
    admin: dict = Depends(require_permission(Permission.USERS_APPROVE)),
) -> dict[str, Any]:
    valid_roles = {r.value for r in Role}
    if req.role not in valid_roles:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid role. Must be one of: {sorted(valid_roles)}",
        )

    target = get_user_by_id(user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Registration request not found")

    updated = approve_signup(user_id, assigned_role=req.role, admin_id=admin["id"])
    write_audit(
        admin["id"],
        admin["username"],
        "signup_approved",
        resource=f"user:{user_id}",
        outcome="success",
        detail=f"assigned_role={req.role}",
        ip_address=get_client_ip(request),
    )
    return {"user": updated, "message": "Account approved"}


@router.post("/admin/signups/{user_id}/reject")
def reject_signup_endpoint(
    user_id: int,
    req: RejectSignupRequest,
    request: Request,
    admin: dict = Depends(require_permission(Permission.USERS_APPROVE)),
) -> dict[str, Any]:
    if user_id == admin["id"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot reject your own active administrator account.",
        )
    target = get_user_by_id(user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Registration request not found")

    updated = reject_signup(user_id, admin_id=admin["id"], reason=req.reason)
    reason_note = (req.reason or "").strip()[:120]
    write_audit(
        admin["id"],
        admin["username"],
        "signup_rejected",
        resource=f"user:{user_id}",
        outcome="success",
        detail=f"reason={reason_note}" if reason_note else "rejected_by_admin",
        ip_address=get_client_ip(request),
    )
    return {"user": updated, "message": "Registration rejected"}


@router.post("/admin/users/{user_id}/suspend")
def suspend_user_endpoint(
    user_id: int,
    request: Request,
    admin: dict = Depends(require_permission(Permission.USERS_APPROVE)),
) -> dict[str, Any]:
    if user_id == admin["id"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot suspend your own account.",
        )
    target = get_user_by_id(user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    updated = set_user_status(user_id, "suspended")
    write_audit(
        admin["id"],
        admin["username"],
        "user_suspended",
        resource=f"user:{user_id}",
        outcome="success",
        detail=f"username={target['username']}",
        ip_address=get_client_ip(request),
    )
    return {"user": updated, "message": "Account suspended"}


@router.post("/admin/users/{user_id}/reactivate")
def reactivate_user_endpoint(
    user_id: int,
    request: Request,
    admin: dict = Depends(require_permission(Permission.USERS_APPROVE)),
) -> dict[str, Any]:
    target = get_user_by_id(user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if not target.get("role"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This registration has no assigned role yet. Approve it instead.",
        )

    updated = set_user_status(user_id, "active")
    write_audit(
        admin["id"],
        admin["username"],
        "user_reactivated",
        resource=f"user:{user_id}",
        outcome="success",
        detail=f"username={target['username']}",
        ip_address=get_client_ip(request),
    )
    return {"user": updated, "message": "Account reactivated"}
