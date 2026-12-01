"""
backend/app/auth/security.py — JWT token creation/validation and password hashing.

Secrets MUST come from environment variables.  Never hardcode them.
"""
from __future__ import annotations

import logging
import re
import time
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from google.auth.exceptions import GoogleAuthError
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token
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


EMAIL_PATTERN = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")

COMMON_PASSWORDS: frozenset[str] = frozenset({
    "1234567890",
    "0123456789",
    "1111111111",
    "0000000000",
    "123456789012",
    "password123",
    "password1234",
    "password!123",
    "passw0rd123",
    "qwerty1234",
    "qwerty12345",
    "qwertyuiop",
    "abcdefghij",
    "admin12345",
    "admin123456",
    "welcome123",
    "welcome1234",
    "letmein123",
    "changeme123",
    "iloveyou12",
    "slotwise123",
    "healthcare1",
    "appointment",
})


def validate_email(email: str) -> str:
    """Normalize and validate an email address."""
    cleaned = email.strip().lower()
    if not cleaned or len(cleaned) > 254 or not EMAIL_PATTERN.match(cleaned):
        raise ValueError("Please provide a valid email address.")
    return cleaned


def validate_password_strength(
    password: str,
    username: str | None = None,
    email: str | None = None,
) -> None:
    """Enforce self-signup password rules (min 10 chars, not in common list)."""
    if len(password) < 10:
        raise ValueError("Password must be at least 10 characters long.")
    if len(password) > 200:
        raise ValueError("Password must be at most 200 characters long.")
    normalized = password.strip().lower()
    if normalized in COMMON_PASSWORDS:
        raise ValueError("This password is too common. Choose a stronger password.")
    if username and normalized == username.strip().lower():
        raise ValueError("Password cannot match your username.")
    if email and "@" in email and normalized == email.strip().lower().split("@", 1)[0]:
        raise ValueError("Password cannot match your email name.")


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


_signup_ip_attempts: dict[str, list[float]] = {}
_signup_email_attempts: dict[str, list[float]] = {}
SIGNUP_RATE_LIMIT_WINDOW = 900  # 15 minutes
SIGNUP_IP_RATE_LIMIT_MAX = 10
SIGNUP_EMAIL_RATE_LIMIT_MAX = 5


def _prune_attempts(store: dict[str, list[float]], key: str, window: int) -> list[float]:
    now = time.time()
    recent = [t for t in store.get(key, []) if now - t < window]
    store[key] = recent
    return recent


def check_signup_rate_limit(ip: str, email: str) -> bool:
    """Return True if signup attempt is allowed under per-IP and per-email windows."""
    ip_recent = _prune_attempts(_signup_ip_attempts, ip, SIGNUP_RATE_LIMIT_WINDOW)
    email_key = email.strip().lower()
    email_recent = _prune_attempts(_signup_email_attempts, email_key, SIGNUP_RATE_LIMIT_WINDOW)
    return len(ip_recent) < SIGNUP_IP_RATE_LIMIT_MAX and len(email_recent) < SIGNUP_EMAIL_RATE_LIMIT_MAX


def record_signup_attempt(ip: str, email: str) -> None:
    """Record a signup request timestamp for IP and email rate limiters."""
    now = time.time()
    _signup_ip_attempts.setdefault(ip, []).append(now)
    _signup_email_attempts.setdefault(email.strip().lower(), []).append(now)


def reset_all_rate_limits() -> int:
    """Clear all in-memory login and signup rate-limit counters. Returns cleared key count."""
    count = len(_login_attempts) + len(_signup_ip_attempts) + len(_signup_email_attempts)
    _login_attempts.clear()
    _signup_ip_attempts.clear()
    _signup_email_attempts.clear()
    return count


def get_client_ip(request: Any) -> str:
    """Return the verified client IP.

    When behind Render/Vercel/Nginx with ProxyHeadersMiddleware trusting only
    the proxy (FORWARDED_ALLOW_IPS), request.client.host is rewritten from
    X-Forwarded-For by the ASGI proxy middleware.
    """
    if getattr(request, "client", None) and getattr(request.client, "host", None):
        return str(request.client.host)
    return "unknown"


class GoogleTokenVerificationError(ValueError):
    """Raised when Google ID token verification fails, carrying a safe server log reason."""

    def __init__(self, reason: str, detail: str = "Invalid Google credential") -> None:
        super().__init__(detail)
        self.reason = reason


def _summarize_client_id(value: str | None) -> str:
    """Return a short non-secret prefix/suffix hint for diagnosing OAuth client ID mismatches."""
    if not value:
        return "none"
    cleaned = str(value).strip()
    if len(cleaned) <= 16:
        return cleaned
    return f"{cleaned[:12]}...{cleaned[-8:]}"


def _classify_google_error(exc: Exception, credential: str, expected_client_id: str) -> str:
    msg = str(exc).lower()
    if isinstance(exc, jwt.InvalidAudienceError) or "wrong audience" in msg or "audience" in msg:
        token_aud: str | None = None
        try:
            unverified = jwt.decode(credential, options={"verify_signature": False})
            aud_val = unverified.get("aud")
            token_aud = str(aud_val) if aud_val is not None else None
        except Exception:  # noqa: BLE001
            token_aud = None
        return (
            "google_audience_mismatch "
            f"(expected_aud={_summarize_client_id(expected_client_id)}, "
            f"token_aud={_summarize_client_id(token_aud)})"
        )
    if isinstance(exc, jwt.ExpiredSignatureError) or "expired" in msg or "too late" in msg:
        return "google_token_expired"
    if "issuer" in msg or "iss" in msg:
        return "google_issuer_mismatch"
    return f"google_token_invalid ({type(exc).__name__})"


def verify_google_id_token(credential: str, expected_client_id: str) -> dict[str, Any]:
    """Verify a Google Identity Services ID token against the configured OAuth Client ID."""
    if not credential or not expected_client_id:
        raise GoogleTokenVerificationError(
            "missing_credential_or_client_id",
            "Missing Google credential or client ID",
        )
    try:
        idinfo = google_id_token.verify_oauth2_token(
            credential,
            google_requests.Request(),
            expected_client_id,
        )
    except (ValueError, GoogleAuthError, jwt.PyJWTError) as exc:
        reason = _classify_google_error(exc, credential, expected_client_id)
        raise GoogleTokenVerificationError(reason) from exc

    if idinfo.get("aud") != expected_client_id:
        raise GoogleTokenVerificationError(
            "google_audience_mismatch "
            f"(expected_aud={_summarize_client_id(expected_client_id)}, "
            f"token_aud={_summarize_client_id(str(idinfo.get('aud') or ''))})",
            "Invalid Google credential audience",
        )
    if idinfo.get("iss") not in ("accounts.google.com", "https://accounts.google.com"):
        raise GoogleTokenVerificationError(
            "google_issuer_mismatch",
            "Invalid Google token issuer",
        )
    return dict(idinfo)
