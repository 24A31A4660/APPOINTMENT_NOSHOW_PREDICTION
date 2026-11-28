"""
backend/main.py — FastAPI application entry point.
SlotWise API (powered by CARE methodology).
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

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


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s API", settings.APP_NAME)
    auth_db.init_auth_tables()
    if auth_db.count_users() == 0:
        logger.warning(
            "Auth DB (%s) has 0 users! Demo logins will return 401 until you run: "
            "python -m scripts.seed_demo_users",
            auth_db.AUTH_DB_PATH.resolve(),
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
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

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
