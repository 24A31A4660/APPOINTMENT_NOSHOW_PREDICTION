"""
backend/app/api/auth.py — Authentication endpoints: login, me, user management.
"""
from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from backend.app.auth import database as auth_db
from backend.app.auth.database import (
    create_user as db_create_user,
)
from backend.app.auth.database import (
    get_user_by_username,
    write_audit,
)
from backend.app.auth.database import (
    list_users as db_list_users,
)
from backend.app.auth.database import (
    update_user as db_update_user,
)
from backend.app.auth.dependencies import get_current_user, require_permission
from backend.app.auth.permissions import Permission, Role
from backend.app.auth.security import (
    JWT_EXPIRY_MINUTES,
    JWT_REMEMBER_EXPIRY_MINUTES,
    check_rate_limit,
    create_access_token,
    hash_password,
    record_login_attempt,
    reset_all_rate_limits,
    reset_rate_limit,
    verify_password,
)
from backend.app.core.env import get_clean_env

logger = logging.getLogger(__name__)
router = APIRouter(tags=["auth"])

DEMO_PASSWORD_ENV_BY_USERNAME: dict[str, str] = {
    "admin": "DEMO_ADMIN_PASSWORD",
    "clinician": "DEMO_CLINICIAN_PASSWORD",
    "coordinator": "DEMO_COORDINATOR_PASSWORD",
    "frontdesk": "DEMO_FRONTDESK_PASSWORD",
    "analyst": "DEMO_ANALYST_PASSWORD",
    "viewer": "DEMO_VIEWER_PASSWORD",
}

# Re-export audit endpoint from this same router for convenience.
# The actual audit log viewing is below, after the user management endpoints.


# ── Schemas ────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=100)
    password: str = Field(..., min_length=1, max_length=200)
    remember_me: bool = False


class DemoLoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=100)
    remember_me: bool = False


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict


class UserCreateRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_]+$")
    password: str = Field(..., min_length=8, max_length=200)
    role: str = Field(...)


class UserUpdateRequest(BaseModel):
    role: str | None = None
    is_active: bool | None = None


def _enforce_login_rate_limit(username: str, client_ip: str) -> None:
    if not check_rate_limit(client_ip):
        logger.warning("Login rate-limited for username=%r client_ip=%s", username, client_ip)
        write_audit(None, username, "login_rate_limited", outcome="denied", ip_address=client_ip)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Try again in 5 minutes.",
        )
    record_login_attempt(client_ip)


def _issue_login_response(
    user: dict, remember_me: bool, client_ip: str, action: str = "login_success"
) -> dict[str, Any]:
    if not user.get("is_active"):
        logger.warning("Login denied: account deactivated username=%r", user["username"])
        write_audit(user["id"], user["username"], "login_inactive", outcome="denied", ip_address=client_ip)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated",
        )

    reset_rate_limit(client_ip)
    ttl_minutes = JWT_REMEMBER_EXPIRY_MINUTES if remember_me else JWT_EXPIRY_MINUTES
    token = create_access_token(user["id"], user["username"], user["role"], expires_minutes=ttl_minutes)
    write_audit(
        user["id"],
        user["username"],
        action,
        outcome="success",
        detail=f"remember={remember_me}",
        ip_address=client_ip,
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in_minutes": ttl_minutes,
        "user": {
            "id": user["id"],
            "username": user["username"],
            "role": user["role"],
        },
    }


# ── Login ──────────────────────────────────────────────────────────────

@router.post("/auth/login")
def login(req: LoginRequest, request: Request) -> dict[str, Any]:
    client_ip = request.client.host if request.client else "unknown"
    _enforce_login_rate_limit(req.username, client_ip)

    user = get_user_by_username(req.username)

    if user is None:
        logger.warning(
            "Login failed: username=%r not found in auth DB (%s)",
            req.username,
            auth_db.AUTH_DB_PATH.resolve(),
        )
        write_audit(None, req.username, "login_failed", outcome="failure", detail="unknown_user", ip_address=client_ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    if not verify_password(req.password, user["password_hash"]):
        logger.warning("Login failed: password mismatch for username=%r client_ip=%s", req.username, client_ip)
        write_audit(user["id"], req.username, "login_failed", outcome="failure", detail="bad_password", ip_address=client_ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    return _issue_login_response(user, req.remember_me, client_ip, action="login_success")


@router.post("/auth/demo-login")
def demo_login(req: DemoLoginRequest, request: Request) -> dict[str, Any]:
    """Direct one-click login for seeded demo roles when ENABLE_DEMO_QUICK_LOGIN=true."""
    if (get_clean_env("ENABLE_DEMO_QUICK_LOGIN", "false") or "false").lower() != "true":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo quick login is disabled",
        )

    client_ip = request.client.host if request.client else "unknown"
    _enforce_login_rate_limit(req.username, client_ip)

    env_var = DEMO_PASSWORD_ENV_BY_USERNAME.get(req.username)
    user = get_user_by_username(req.username) if env_var else None
    configured_pw = get_clean_env(env_var) if env_var else None

    if user is None or not configured_pw or not verify_password(configured_pw, user["password_hash"]):
        logger.warning(
            "Demo quick-login rejected for username=%r (env=%s, db=%s)",
            req.username,
            env_var,
            auth_db.AUTH_DB_PATH.resolve(),
        )
        write_audit(
            user["id"] if user else None,
            req.username,
            "demo_login_failed",
            outcome="failure",
            ip_address=client_ip,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    return _issue_login_response(user, req.remember_me, client_ip, action="demo_login_success")


# ── Current user ───────────────────────────────────────────────────────

@router.get("/auth/me")
def get_me(user: dict = Depends(get_current_user)) -> dict[str, Any]:
    return {
        "id": user["id"],
        "username": user["username"],
        "role": user["role"],
        "is_active": bool(user.get("is_active", True)),
    }


# ── Admin-only: user management ───────────────────────────────────────

@router.get("/auth/users")
def list_users_endpoint(user: dict = Depends(require_permission(Permission.ADMIN_USERS))) -> dict[str, Any]:
    return {"users": db_list_users()}


@router.post("/auth/users", status_code=201)
def create_user_endpoint(
    req: UserCreateRequest,
    request: Request,
    user: dict = Depends(require_permission(Permission.ADMIN_USERS)),
) -> dict[str, Any]:
    # Validate role
    valid_roles = {r.value for r in Role}
    if req.role not in valid_roles:
        raise HTTPException(status_code=400, detail=f"Invalid role. Must be one of: {sorted(valid_roles)}")

    # Check duplicate
    if get_user_by_username(req.username):
        raise HTTPException(status_code=409, detail="Username already exists")

    new_user = db_create_user(req.username, hash_password(req.password), req.role)

    write_audit(
        user["id"], user["username"], "user_created",
        resource=f"user:{new_user['id']}",
        detail=f"role={req.role}",
        ip_address=request.client.host if request.client else None,
    )

    return {
        "id": new_user["id"],
        "username": new_user["username"],
        "role": new_user["role"],
        "is_active": bool(new_user.get("is_active", True)),
    }


@router.patch("/auth/users/{user_id}")
def update_user_endpoint(
    user_id: int,
    req: UserUpdateRequest,
    request: Request,
    user: dict = Depends(require_permission(Permission.ADMIN_USERS)),
) -> dict[str, Any]:
    # Validate role if provided
    if req.role is not None:
        valid_roles = {r.value for r in Role}
        if req.role not in valid_roles:
            raise HTTPException(status_code=400, detail=f"Invalid role. Must be one of: {sorted(valid_roles)}")

    is_active_int = int(req.is_active) if req.is_active is not None else None
    updated = db_update_user(user_id, role=req.role, is_active=is_active_int)

    if updated is None:
        raise HTTPException(status_code=404, detail="User not found")

    changes = []
    if req.role is not None:
        changes.append(f"role={req.role}")
    if req.is_active is not None:
        changes.append(f"is_active={req.is_active}")

    write_audit(
        user["id"], user["username"], "user_updated",
        resource=f"user:{user_id}",
        detail=", ".join(changes) if changes else "no changes",
        ip_address=request.client.host if request.client else None,
    )

    return updated


@router.post("/auth/rate-limits/reset")
def reset_rate_limits_endpoint(
    request: Request,
    ip: str | None = None,
    user: dict = Depends(require_permission(Permission.ADMIN_USERS)),
) -> dict[str, Any]:
    """Admin-only endpoint to clear login rate-limit counters."""
    if ip:
        reset_rate_limit(ip)
        cleared = 1
    else:
        cleared = reset_all_rate_limits()

    write_audit(
        user["id"],
        user["username"],
        "rate_limit_reset",
        resource=f"ip:{ip}" if ip else "all",
        detail=f"cleared={cleared}",
        ip_address=request.client.host if request.client else None,
    )
    return {"cleared": cleared}
