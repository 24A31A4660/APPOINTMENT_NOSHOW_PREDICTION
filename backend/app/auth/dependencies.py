"""
backend/app/auth/dependencies.py — FastAPI dependency injection for auth.

Usage in routes:
    from backend.app.auth.dependencies import require_permission
    from backend.app.auth.permissions import Permission

    @router.get("/predict")
    def predict(user = Depends(require_permission(Permission.PREDICT_INDIVIDUAL))):
        ...
"""
from __future__ import annotations

import logging
from collections.abc import Callable

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.app.auth.database import get_user_by_id, write_audit
from backend.app.auth.permissions import Permission, has_permission
from backend.app.auth.security import decode_access_token, get_client_ip

logger = logging.getLogger(__name__)

_bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> dict:
    """Extract and validate the JWT, returning the user record."""
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(credentials.credentials)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    user = get_user_by_id(user_id)

    user_status = user.get("status", "active") if user else None
    if user is None or not user.get("is_active") or user_status != "active" or not user.get("role"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account deactivated or not found",
        )

    # Attach to request state for audit logging
    request.state.user = user
    return user


def require_permission(perm: Permission) -> Callable:
    """
    Returns a FastAPI dependency that checks the user has a specific permission.
    Logs denied attempts to the audit log.
    """
    async def _check(
        request: Request,
        user: dict = Depends(get_current_user),
    ) -> dict:
        role = user.get("role", "")
        if not has_permission(role, perm):
            write_audit(
                user_id=user.get("id"),
                username=user.get("username"),
                action="access_denied",
                resource=f"{request.method} {request.url.path}",
                outcome="denied",
                detail=f"Missing permission: {perm.value}",
                ip_address=get_client_ip(request),
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )
        return user

    return _check
