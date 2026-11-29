"""backend/app/core/model_cache.py — Model loading, caching, and startup smoke check."""
from __future__ import annotations

import logging
import math
from typing import Any

logger = logging.getLogger(__name__)

_ARTIFACT: dict[str, Any] | None = None
_SMOKE_CHECK_PASSED: bool = False
_LAST_SMOKE_RESULT: dict[str, Any] | None = None

_SMOKE_INPUT_ROW: dict[str, Any] = {
    "Gender": "F",
    "Age": 37,
    "ScheduledDay": "2016-05-01T08:00:00Z",
    "AppointmentDay": "2016-05-10T00:00:00Z",
    "Scholarship": 0,
    "Hipertension": 0,
    "Diabetes": 0,
    "Alcoholism": 0,
    "Handcap": 0,
}


def run_model_smoke_check(artifact: dict[str, Any] | None = None) -> dict[str, Any]:
    """Verify the loaded model artifact can execute a full 1-row prediction."""
    from ml.predict import predict_single

    art = artifact or get_artifact()
    result = predict_single(_SMOKE_INPUT_ROW, artifact=art)
    prob = float(result["prob_calibrated"])
    if not math.isfinite(prob) or not (0.0 <= prob <= 1.0):
        raise ValueError(f"Model smoke prediction returned out-of-range probability: {prob!r}")
    return result


def warm_model_cache() -> None:
    """Pre-load the model on startup and run a 1-row prediction smoke check."""
    global _SMOKE_CHECK_PASSED, _LAST_SMOKE_RESULT
    from backend.app.core.config import settings

    if not settings.model_exists:
        _SMOKE_CHECK_PASSED = False
        _LAST_SMOKE_RESULT = None
        logger.warning("Model artifact not found at %s — training required", settings.model_path)
        return

    try:
        art = get_artifact()
        smoke = run_model_smoke_check(art)
        _SMOKE_CHECK_PASSED = True
        _LAST_SMOKE_RESULT = smoke
        logger.info(
            "Startup model check passed: model=%s, smoke_prob=%.4f, risk=%s",
            smoke.get("model"),
            smoke.get("prob_calibrated"),
            smoke.get("risk_category"),
        )
    except Exception as exc:
        _SMOKE_CHECK_PASSED = False
        _LAST_SMOKE_RESULT = None
        invalidate_cache()
        if settings.ENVIRONMENT.lower() == "production":
            logger.exception("FATAL: Startup model load/predict smoke check failed: %s", exc)
            raise RuntimeError(f"Model startup check failed: {exc}") from exc
        logger.warning("Could not pre-load/verify model on startup: %s", exc)


def get_artifact() -> dict[str, Any]:
    global _ARTIFACT
    if _ARTIFACT is None:
        import joblib

        from backend.app.core.config import settings

        logger.info("Loading model artifact from %s", settings.model_path)
        _ARTIFACT = joblib.load(settings.model_path)
    return _ARTIFACT


def invalidate_cache() -> None:
    global _ARTIFACT, _SMOKE_CHECK_PASSED, _LAST_SMOKE_RESULT
    _ARTIFACT = None
    _SMOKE_CHECK_PASSED = False
    _LAST_SMOKE_RESULT = None
    logger.info("Model cache invalidated")


def is_model_loaded() -> bool:
    return _ARTIFACT is not None


def is_smoke_check_passed() -> bool:
    return _SMOKE_CHECK_PASSED
