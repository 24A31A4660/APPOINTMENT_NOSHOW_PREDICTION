"""
backend/app/api/auth.py — Authentication endpoints: login, me, user management.
"""
from __future__ import annotations

import logging
import re
import secrets
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from backend.app.auth import database as auth_db
from backend.app.auth.database import (
    create_pending_signup as db_create_pending_signup,
)
from backend.app.auth.database import (
    create_user as db_create_user,
)
from backend.app.auth.database import (
    get_user_by_email,
    get_user_by_id,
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
    check_signup_rate_limit,
    create_access_token,
    get_client_ip,
    hash_password,
    record_login_attempt,
    record_signup_attempt,
    reset_all_rate_limits,
    reset_rate_limit,
    validate_email,
    validate_password_strength,
    verify_google_id_token,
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


class GoogleAuthRequest(BaseModel):
    credential: str = Field(..., min_length=10, max_length=8192)
    remember_me: bool = False


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict


SIGNUP_GENERIC_MESSAGE = "If this email can be registered, your request has been received."

REQUESTED_ROLE_ALIASES: dict[str, Role] = {
    "clinician": Role.CLINICIAN,
    "coordinator": Role.CARE_COORDINATOR,
    "care_coordinator": Role.CARE_COORDINATOR,
    "frontdesk": Role.FRONT_DESK,
    "front_desk": Role.FRONT_DESK,
    "analyst": Role.ANALYST,
    "viewer": Role.VIEWER,
}


class SignupRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=254)
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(..., min_length=1, max_length=200)
    requested_role: str = Field(...)
    website: str = Field(default="", max_length=200)


class UserCreateRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_]+$")
    password: str = Field(..., min_length=8, max_length=200)
    role: str = Field(...)
    full_name: str = Field(default="", max_length=120)
    email: str | None = Field(default=None, max_length=254)


class UserUpdateRequest(BaseModel):
    role: str | None = None
    is_active: bool | None = None


def _enforce_login_rate_limit(username: str, client_ip: str) -> None:
    if not check_rate_limit(client_ip):
        logger.warning(
            "Auth rejected: reason=rate_limited username=%r client_ip=%s",
            username,
            client_ip,
        )
        write_audit(None, username, "login_rate_limited", outcome="denied", ip_address=client_ip)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Try again in 5 minutes.",
        )
    record_login_attempt(client_ip)


def _issue_login_response(
    user: dict, remember_me: bool, client_ip: str, action: str = "login_success"
) -> dict[str, Any]:
    user_status = user.get("status", "active" if user.get("is_active") else "suspended")
    if user_status == "pending":
        logger.warning(
            "Auth rejected: reason=pending_user action=%s username=%r user_id=%s status=%s client_ip=%s",
            action,
            user["username"],
            user["id"],
            user_status,
            client_ip,
        )
        write_audit(user["id"], user["username"], "login_blocked_pending", outcome="denied", ip_address=client_ip)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is awaiting admin approval.",
        )
    if user_status == "rejected":
        logger.warning(
            "Auth rejected: reason=rejected_user action=%s username=%r user_id=%s status=%s client_ip=%s",
            action,
            user["username"],
            user["id"],
            user_status,
            client_ip,
        )
        write_audit(user["id"], user["username"], "login_blocked_rejected", outcome="denied", ip_address=client_ip)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your registration request was not approved.",
        )
    if user_status == "suspended" or not user.get("is_active"):
        logger.warning(
            "Auth rejected: reason=inactive_user action=%s username=%r user_id=%s status=%s is_active=%s client_ip=%s",
            action,
            user["username"],
            user["id"],
            user_status,
            user.get("is_active"),
            client_ip,
        )
        write_audit(user["id"], user["username"], "login_inactive", outcome="denied", ip_address=client_ip)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated",
        )
    if not user.get("role"):
        logger.warning(
            "Auth rejected: reason=pending_user_no_role action=%s username=%r user_id=%s status=%s client_ip=%s",
            action,
            user["username"],
            user["id"],
            user_status,
            client_ip,
        )
        write_audit(user["id"], user["username"], "login_blocked_pending", outcome="denied", ip_address=client_ip)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is awaiting admin approval.",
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
    client_ip = get_client_ip(request)
    _enforce_login_rate_limit(req.username, client_ip)

    user = get_user_by_username(req.username)

    if user is None:
        logger.warning(
            "Login rejected: reason=user_not_found username=%r db_dialect=%s client_ip=%s",
            req.username,
            auth_db.get_auth_dialect(),
            client_ip,
        )
        write_audit(None, req.username, "login_failed", outcome="failure", detail="user_not_found", ip_address=client_ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    if not verify_password(req.password, user["password_hash"]):
        logger.warning(
            "Login rejected: reason=wrong_password username=%r user_id=%s client_ip=%s",
            req.username,
            user["id"],
            client_ip,
        )
        write_audit(user["id"], req.username, "login_failed", outcome="failure", detail="wrong_password", ip_address=client_ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    return _issue_login_response(user, req.remember_me, client_ip, action="login_success")


@router.post("/auth/demo-login")
def demo_login(req: DemoLoginRequest, request: Request) -> dict[str, Any]:
    """Direct one-click login for seeded demo roles when ENABLE_DEMO_QUICK_LOGIN=true."""
    client_ip = get_client_ip(request)
    if (get_clean_env("ENABLE_DEMO_QUICK_LOGIN", "false") or "false").lower() != "true":
        logger.warning(
            "Demo login rejected: reason=demo_login_disabled username=%r client_ip=%s",
            req.username,
            client_ip,
        )
        write_audit(
            None,
            req.username,
            "demo_login_failed",
            outcome="denied",
            detail="demo_login_disabled",
            ip_address=client_ip,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo quick login is disabled",
        )

    _enforce_login_rate_limit(req.username, client_ip)

    env_var = DEMO_PASSWORD_ENV_BY_USERNAME.get(req.username)
    user = get_user_by_username(req.username) if env_var else None
    configured_pw = get_clean_env(env_var) if env_var else None

    if not env_var:
        reason = "unknown_demo_username"
    elif user is None:
        reason = "user_not_found"
    elif not configured_pw:
        reason = f"demo_password_env_unset:{env_var}"
    elif not verify_password(configured_pw, user["password_hash"]):
        reason = "wrong_password"
    else:
        reason = ""

    if reason:
        logger.warning(
            "Demo login rejected: reason=%s username=%r db_dialect=%s client_ip=%s",
            reason,
            req.username,
            auth_db.get_auth_dialect(),
            client_ip,
        )
        write_audit(
            user["id"] if user else None,
            req.username,
            "demo_login_failed",
            outcome="failure",
            detail=reason[:120],
            ip_address=client_ip,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    return _issue_login_response(user, req.remember_me, client_ip, action="demo_login_success")


# ── Self-registration (pending admin approval) ─────────────────────────

@router.post("/auth/signup", status_code=status.HTTP_202_ACCEPTED)
def signup(req: SignupRequest, request: Request) -> dict[str, str]:
    """
    Create a pending account awaiting admin approval.
    Never grants a role/permissions directly and returns a uniform generic response
    to prevent account enumeration.
    """
    client_ip = get_client_ip(request)

    # Honeypot trap — bots that populate the hidden field get the same generic response
    if req.website.strip():
        logger.warning("Signup honeypot triggered from ip=%s", client_ip)
        write_audit(None, None, "signup_honeypot_blocked", outcome="denied", ip_address=client_ip)
        return {"message": SIGNUP_GENERIC_MESSAGE, "status": "pending"}

    try:
        clean_email = validate_email(req.email)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc

    clean_full_name = req.full_name.strip()
    if len(clean_full_name) < 2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Please enter your full name (at least 2 characters).",
        )

    clean_username = req.username.strip()
    role_key = req.requested_role.strip().lower()
    if role_key == Role.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Admin role cannot be requested during self-registration.",
        )
    mapped_role = REQUESTED_ROLE_ALIASES.get(role_key)
    if mapped_role is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Requested role must be one of: clinician, coordinator, frontdesk, analyst, viewer.",
        )

    try:
        validate_password_strength(req.password, username=clean_username, email=clean_email)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc

    if not check_signup_rate_limit(client_ip, clean_email):
        logger.warning("Signup rate-limited ip=%s", client_ip)
        write_audit(None, clean_username, "signup_rate_limited", outcome="denied", ip_address=client_ip)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many registration attempts. Please try again later.",
        )
    record_signup_attempt(client_ip, clean_email)

    existing_user = get_user_by_username(clean_username)
    existing_email = get_user_by_email(clean_email)
    if existing_user or existing_email:
        logger.info("Duplicate signup attempt ignored (ip=%s)", client_ip)
        write_audit(
            None,
            clean_username,
            "signup_duplicate_ignored",
            outcome="ignored",
            detail="duplicate_username_or_email",
            ip_address=client_ip,
        )
        return {"message": SIGNUP_GENERIC_MESSAGE, "status": "pending"}

    created = db_create_pending_signup(
        username=clean_username,
        email=clean_email,
        full_name=clean_full_name,
        password_hash=hash_password(req.password),
        requested_role=mapped_role.value,
    )
    write_audit(
        created["id"],
        created["username"],
        "signup_requested",
        resource=f"user:{created['id']}",
        outcome="success",
        detail=f"requested_role={mapped_role.value}",
        ip_address=client_ip,
    )
    return {"message": SIGNUP_GENERIC_MESSAGE, "status": "pending"}


# ── Google Identity Services Sign-In ──────────────────────────────────

def _derive_google_username(email: str) -> str:
    local = email.split("@", 1)[0]
    cleaned = re.sub(r"[^a-zA-Z0-9_.-]+", "_", local).strip("._-") or "google_user"
    base = cleaned[:40]
    if len(base) < 3:
        base = f"{base}_user"
    candidate = base
    suffix = 1
    while get_user_by_username(candidate) is not None:
        candidate = f"{base[:34]}_{suffix}"
        suffix += 1
    return candidate


@router.post("/auth/google")
def google_auth(req: GoogleAuthRequest, request: Request) -> Any:
    """
    Verify a Google Identity Services ID token on the backend and enforce local RBAC:
    - Registered active users sign in using their DB role (never trusting Google for authz).
    - Pending/rejected/suspended users remain blocked with lifecycle messages.
    - Unregistered verified emails create a pending approval request and never receive a token.
    """
    client_ip = get_client_ip(request)
    _enforce_login_rate_limit("google", client_ip)

    expected_client_id = (get_clean_env("GOOGLE_CLIENT_ID", "") or "").strip()
    if not expected_client_id:
        logger.warning(
            "Google sign-in rejected: reason=google_client_id_not_configured client_ip=%s",
            client_ip,
        )
        write_audit(None, None, "google_login_failed", outcome="denied", detail="google_client_id_not_configured", ip_address=client_ip)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google sign-in is not configured on the server.",
        )

    try:
        idinfo = verify_google_id_token(req.credential, expected_client_id)
    except ValueError as exc:
        reason = getattr(exc, "reason", "invalid_id_token")
        logger.warning(
            "Google sign-in rejected: reason=%s client_ip=%s",
            reason,
            client_ip,
        )
        write_audit(None, None, "google_login_failed", outcome="failure", detail=reason[:120], ip_address=client_ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Google credential",
        ) from exc

    raw_email = str(idinfo.get("email") or "").strip().lower()
    if idinfo.get("email_verified") is not True or not raw_email:
        logger.warning(
            "Google sign-in rejected: reason=google_email_unverified client_ip=%s",
            client_ip,
        )
        write_audit(None, None, "google_login_failed", outcome="denied", detail="google_email_unverified", ip_address=client_ip)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Google email address must be verified.",
        )

    existing_user = get_user_by_email(raw_email)
    if existing_user is not None:
        return _issue_login_response(
            existing_user,
            req.remember_me,
            client_ip,
            action="google_login_success",
        )

    email_domain = raw_email.split("@", 1)[1] if "@" in raw_email else ""
    if not check_signup_rate_limit(client_ip, raw_email):
        logger.warning(
            "Google sign-in rejected: reason=email_not_registered_signup_rate_limited email_domain=%s client_ip=%s",
            email_domain,
            client_ip,
        )
        write_audit(None, None, "signup_rate_limited", outcome="denied", detail="source=google", ip_address=client_ip)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many registration attempts. Please try again later.",
        )
    record_signup_attempt(client_ip, raw_email)

    derived_username = _derive_google_username(raw_email)
    display_name = str(idinfo.get("name") or derived_username).strip()[:120]
    created = db_create_pending_signup(
        username=derived_username,
        email=raw_email,
        full_name=display_name,
        password_hash=hash_password(secrets.token_urlsafe(32)),
        requested_role=Role.VIEWER.value,
    )
    logger.warning(
        "Google sign-in rejected: reason=email_not_registered email_domain=%s created_pending_user=%r user_id=%s client_ip=%s",
        email_domain,
        derived_username,
        created["id"],
        client_ip,
    )
    write_audit(
        created["id"],
        created["username"],
        "signup_requested",
        resource=f"user:{created['id']}",
        outcome="success",
        detail="source=google",
        ip_address=client_ip,
    )
    return JSONResponse(
        status_code=status.HTTP_202_ACCEPTED,
        content={
            "status": "pending",
            "message": "Your account is awaiting admin approval.",
        },
    )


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

    # Check duplicate username & optional email
    if get_user_by_username(req.username):
        raise HTTPException(status_code=409, detail="Username already exists")

    clean_email: str | None = None
    if req.email and req.email.strip():
        try:
            clean_email = validate_email(req.email)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        if get_user_by_email(clean_email):
            raise HTTPException(status_code=409, detail="Email already exists")

    clean_full_name = req.full_name.strip()
    new_user = db_create_user(
        req.username,
        hash_password(req.password),
        req.role,
        full_name=clean_full_name,
        email=clean_email,
    )

    write_audit(
        user["id"], user["username"], "user_created",
        resource=f"user:{new_user['id']}",
        detail=f"role={req.role}",
        ip_address=get_client_ip(request),
    )

    return {
        "id": new_user["id"],
        "username": new_user["username"],
        "full_name": new_user.get("full_name", ""),
        "email": new_user.get("email"),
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

    if user_id == user["id"] and (
        req.is_active is False or (req.role is not None and req.role != Role.ADMIN.value)
    ):
        raise HTTPException(
            status_code=400,
            detail="You cannot deactivate or demote your own administrator account.",
        )

    target_user = get_user_by_id(user_id)
    if target_user is None:
        raise HTTPException(status_code=404, detail="User not found")
    if req.is_active is True and not (req.role or target_user.get("role")):
        raise HTTPException(
            status_code=400,
            detail="Pending or rejected accounts without a role must be approved with an assigned role.",
        )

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
        ip_address=get_client_ip(request),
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
        ip_address=get_client_ip(request),
    )
    return {"cleared": cleared}
