"""
backend/app/auth/security.py — JWT token creation/validation and password hashing.

Secrets MUST come from environment variables.  Never hardcode them.
"""
from __future__ import annotations

import logging
import time
from datetime import UTC, datetime, timedelta

import jwt
from passlib.context import CryptContext

from backend.app.core.env import get_clean_env, load_project_env

load_project_env()

logger = logging.getLogger(__name__)

# ── Password hashing ──────────────────────────────────────────────────
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(plain: str) -> str:
    return pwd_context.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


# ── JWT ────────────────────────────────────────────────────────────────
JWT_SECRET = get_clean_env("JWT_SECRET", "") or ""
JWT_ALGORITHM = "HS256"
JWT_EXPIRY_MINUTES = int(get_clean_env("JWT_EXPIRY_MINUTES", "60") or "60")
JWT_REMEMBER_EXPIRY_MINUTES = int(get_clean_env("JWT_REMEMBER_EXPIRY_MINUTES", "1440") or "1440")

if not JWT_SECRET:
    # Fallback for development only — printed as warning (>=32 bytes for HS256)
    JWT_SECRET = "INSECURE-DEV-SECRET-CHANGE-ME-FOR-PRODUCTION"
    logger.warning("JWT_SECRET not set — using insecure default.  Set it in .env for production.")


def create_access_token(
    user_id: int,
    username: str,
    role: str,
    expires_minutes: int | None = None,
) -> str:
    now = datetime.now(UTC)
    ttl = expires_minutes if expires_minutes is not None else JWT_EXPIRY_MINUTES
    payload = {
        "sub": str(user_id),
        "username": username,
        "role": role,
        "iat": now,
        "exp": now + timedelta(minutes=ttl),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict | None:
    """Decode and validate a JWT.  Returns payload dict or None."""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


# ── Rate limiter (in-memory, demo-grade) ──────────────────────────────
_login_attempts: dict[str, list[float]] = {}
RATE_LIMIT_WINDOW = 300  # 5 minutes
RATE_LIMIT_MAX = 10       # max attempts per window


def check_rate_limit(key: str) -> bool:
    """Return True if the request is allowed, False if rate-limited."""
    now = time.time()
    attempts = _login_attempts.get(key, [])
    # Prune old entries
    attempts = [t for t in attempts if now - t < RATE_LIMIT_WINDOW]
    _login_attempts[key] = attempts
    return len(attempts) < RATE_LIMIT_MAX


def record_login_attempt(key: str):
    """Record a login attempt for rate limiting."""
    _login_attempts.setdefault(key, []).append(time.time())


def reset_rate_limit(key: str):
    """Reset rate limit after successful login or admin reset."""
    _login_attempts.pop(key, None)


def reset_all_rate_limits() -> int:
    """Clear all in-memory login rate-limit counters. Returns cleared key count."""
    count = len(_login_attempts)
    _login_attempts.clear()
    return count
