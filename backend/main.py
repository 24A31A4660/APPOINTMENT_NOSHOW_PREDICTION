"""
backend/main.py — FastAPI application entry point.
SlotWise API (powered by CARE methodology).
"""
from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.api import (
    admin_signups as admin_signups_router,
)
from backend.app.api import (
    appointments,
    dashboard,
    dataset,
    explainability,
    fairness,
    health,
    interventions,
    monitoring,
    predict,
    simulator,
)
from backend.app.api import audit_log as audit_log_router
from backend.app.api import models as models_router
from backend.app.api.auth import router as auth_router
from backend.app.auth import database as auth_db
from backend.app.core.config import settings
from backend.app.core.model_cache import warm_model_cache

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)


def _maybe_bootstrap_admin() -> None:
    """
    If no active admin exists in the auth DB, create or promote an admin using:
      ADMIN_BOOTSTRAP_USERNAME  – login username (required when creating new admin)
      ADMIN_BOOTSTRAP_PASSWORD  – must pass strength checks (never logged)
      ADMIN_BOOTSTRAP_EMAIL     – (optional) matches/promotes existing user by email

    Safely skipped whenever at least one active admin already exists.
    """
    active_admins = auth_db.count_active_admins()
    if active_admins > 0:
        logger.info("Admin bootstrap skipped: active admin already exists (active_admins=%d).", active_admins)
        return
    username = os.getenv("ADMIN_BOOTSTRAP_USERNAME", "").strip()
    email = os.getenv("ADMIN_BOOTSTRAP_EMAIL", "").strip()
    if not username and not email:
        logger.info(
            "Admin bootstrap skipped: ADMIN_BOOTSTRAP_USERNAME and ADMIN_BOOTSTRAP_EMAIL are not set."
        )
        return
    try:
        from scripts.bootstrap_admin import main as _bootstrap  # noqa: PLC0415
        rc = _bootstrap()
        after_active_admins = auth_db.count_active_admins()
        after_total = auth_db.count_users()
        if rc == 0:
            logger.info(
                "Admin bootstrap completed via startup env vars (active_admins=%d, user_count=%d).",
                after_active_admins,
                after_total,
            )
        else:
            logger.error(
                "Admin bootstrap failed (exit_code=%s, active_admins=%d, user_count=%d) — check ADMIN_BOOTSTRAP_* env vars.",
                rc,
                after_active_admins,
                after_total,
            )
    except SystemExit as exc:
        logger.error("Admin bootstrap exited with code %s — check env vars.", exc.code)
    except Exception as exc:  # noqa: BLE001
        logger.error("Admin bootstrap failed: %s", type(exc).__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.validate_production_secrets()
    logger.info("Starting %s API (env=%s)", settings.APP_NAME, settings.ENVIRONMENT)
    auth_db.init_auth_tables()
    _maybe_bootstrap_admin()
    summary = auth_db.get_user_counts_summary()
    logger.info(
        "Auth DB ready (dialect=%s, user_count=%d, active_admins=%d, by_role=%s, by_status=%s)",
        auth_db.get_auth_dialect(),
        summary["total"],
        summary["active_admins"],
        summary["by_role"],
        summary["by_status"],
    )
    if summary["total"] == 0:
        logger.warning(
            "Auth DB (%s) has 0 users! Run: python -m scripts.bootstrap_admin",
            auth_db.get_auth_dialect(),
        )
    warm_model_cache()
    yield
    logger.info("Shutting down %s API", settings.APP_NAME)


app = FastAPI(
    title=f"{settings.APP_NAME} API",
    description=f"{settings.APP_TAGLINE} — Appointment No-Show Intelligence (CARE Methodology)",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_origin_regex=settings.CORS_ORIGIN_REGEX or None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def _unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    """Never return stack traces or internal paths to API clients."""
    logger.exception("Unhandled server exception: %s", type(exc).__name__)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})

# Trust Render's proxy so rate-limiting reads the real client IP from X-Forwarded-For.
# In development (no X-Forwarded-For header) this is a no-op.
_forwarded_allow_ips = os.getenv("FORWARDED_ALLOW_IPS", "127.0.0.1")
try:
    from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware  # type: ignore[import-untyped]
    app.add_middleware(ProxyHeadersMiddleware, trusted_hosts=_forwarded_allow_ips)
except ImportError:
    pass  # Only available when uvicorn is installed (always true on Render)

# Public endpoints (no auth)
app.include_router(health.router, prefix="/api")

# Auth endpoints (login is public, /me requires token)
app.include_router(auth_router, prefix="/api")

# Protected endpoints (auth applied inside each router)
app.include_router(dashboard.router, prefix="/api")
app.include_router(dataset.router, prefix="/api")
app.include_router(models_router.router, prefix="/api")
app.include_router(predict.router, prefix="/api")
app.include_router(explainability.router, prefix="/api")
app.include_router(fairness.router, prefix="/api")
app.include_router(interventions.router, prefix="/api")
app.include_router(simulator.router, prefix="/api")
app.include_router(monitoring.router, prefix="/api")
app.include_router(appointments.router, prefix="/api")
app.include_router(audit_log_router.router, prefix="/api")
app.include_router(admin_signups_router.router, prefix="/api")
