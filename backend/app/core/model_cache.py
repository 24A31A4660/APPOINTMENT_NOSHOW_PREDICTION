"""backend/app/core/model_cache.py — Lazy model loading and caching."""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

_ARTIFACT: dict | None = None


def warm_model_cache() -> None:
    """Pre-load model on startup if available."""
    try:
        from backend.app.core.config import settings
        if settings.model_exists:
            get_artifact()
            logger.info("Model artifact loaded into cache")
        else:
            logger.warning("Model artifact not found — training required")
    except Exception as e:
        logger.warning("Could not pre-load model: %s", e)


def get_artifact() -> dict:
    global _ARTIFACT
    if _ARTIFACT is None:
        import joblib

        from backend.app.core.config import settings
        logger.info("Loading model artifact from %s", settings.model_path)
        _ARTIFACT = joblib.load(settings.model_path)
    return _ARTIFACT


def invalidate_cache() -> None:
    global _ARTIFACT
    _ARTIFACT = None
    logger.info("Model cache invalidated")


def is_model_loaded() -> bool:
    return _ARTIFACT is not None
