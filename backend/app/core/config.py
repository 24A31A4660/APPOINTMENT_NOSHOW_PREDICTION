"""backend/app/core/config.py — Application configuration."""
from __future__ import annotations

import os
import sys
from pathlib import Path

from backend.app.core.env import PROJECT_ROOT, get_clean_env, load_project_env

load_project_env()

# ── Default DATA_DIR: /data on Render (persistent disk), or project-local ──
_DEFAULT_DATA_DIR = os.getenv(
    "DATA_DIR",
    "/data" if Path("/data").exists() and not Path("/data/.gitkeep").exists() else str(PROJECT_ROOT / "data"),
)

_INSECURE_JWT_DEFAULTS = {"", "change-this-to-a-random-64-char-string", "slotwise-dev-secret"}


class Settings:
    APP_NAME: str = get_clean_env("APP_NAME", "SlotWise") or "SlotWise"
    APP_TAGLINE: str = get_clean_env("APP_TAGLINE", "Predict. Prevent. Optimize.") or "Predict. Prevent. Optimize."
    MODEL_DIR: str = os.getenv("MODEL_DIR", str(PROJECT_ROOT / "models" / "artifacts"))
    DATA_DIR: str = _DEFAULT_DATA_DIR
    RAW_CSV: str = os.getenv("RAW_CSV", str(PROJECT_ROOT / "data" / "raw" / "KaggleV2-May-2016.csv"))
    REPORTS_DIR: str = os.getenv("REPORTS_DIR", str(PROJECT_ROOT / "reports"))
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    # Support CORS_ORIGINS (preferred) with fallback to ALLOWED_ORIGINS; never allow '*' with credentials
    _raw_origins: str = (
        get_clean_env("CORS_ORIGINS")
        or get_clean_env("ALLOWED_ORIGINS")
        or "http://localhost:5173,http://localhost:4173,http://localhost:3000"
    )
    ALLOWED_ORIGINS: list[str] = [
        o.strip().rstrip("/")
        for o in _raw_origins.split(",")
        if o.strip() and o.strip() != "*"
    ]
    CORS_ORIGIN_REGEX: str = get_clean_env("CORS_ORIGIN_REGEX", "") or ""

    # Auth
    JWT_SECRET: str = get_clean_env("JWT_SECRET", "") or ""
    JWT_EXPIRY_MINUTES: int = int(get_clean_env("JWT_EXPIRY_MINUTES", "60") or "60")
    JWT_REMEMBER_EXPIRY_MINUTES: int = int(get_clean_env("JWT_REMEMBER_EXPIRY_MINUTES", "1440") or "1440")
    ENABLE_DEMO_QUICK_LOGIN: bool = (
        get_clean_env("ENABLE_DEMO_QUICK_LOGIN", "false") or "false"
    ).lower() == "true"

    # Production guard: fail loudly if JWT_SECRET is missing or is a known default.
    # Only enforced when ENVIRONMENT=production (Render sets this automatically).
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")

    def validate_production_secrets(self) -> None:
        """Call at startup. Raises SystemExit if production secrets are insecure."""
        if self.ENVIRONMENT.lower() != "production":
            return
        if self.JWT_SECRET.lower() in _INSECURE_JWT_DEFAULTS or len(self.JWT_SECRET) < 32:
            print(
                "FATAL: JWT_SECRET is missing or uses an insecure default value. "
                "Set a random 64-character string in the Render environment variables.",
                file=sys.stderr,
            )
            sys.exit(1)

    @property
    def model_path(self) -> Path:
        return Path(self.MODEL_DIR) / "care_model.joblib"

    @property
    def metadata_path(self) -> Path:
        return Path(self.MODEL_DIR) / "training_metadata.json"

    @property
    def metrics_dir(self) -> Path:
        return Path(self.REPORTS_DIR) / "metrics"

    @property
    def model_exists(self) -> bool:
        return self.model_path.exists()


settings = Settings()
