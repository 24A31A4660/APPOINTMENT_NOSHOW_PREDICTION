"""backend/app/core/config.py — Application configuration."""
from __future__ import annotations

import os
from pathlib import Path

from backend.app.core.env import PROJECT_ROOT, get_clean_env, load_project_env

load_project_env()


class Settings:
    APP_NAME: str = get_clean_env("APP_NAME", "SlotWise") or "SlotWise"
    APP_TAGLINE: str = get_clean_env("APP_TAGLINE", "Predict. Prevent. Optimize.") or "Predict. Prevent. Optimize."
    MODEL_DIR: str = os.getenv("MODEL_DIR", str(PROJECT_ROOT / "models" / "artifacts"))
    DATA_DIR: str = os.getenv("DATA_DIR", str(PROJECT_ROOT / "data"))
    RAW_CSV: str = os.getenv("RAW_CSV", str(PROJECT_ROOT / "data" / "raw" / "KaggleV2-May-2016.csv"))
    REPORTS_DIR: str = os.getenv("REPORTS_DIR", str(PROJECT_ROOT / "reports"))
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    ALLOWED_ORIGINS: list[str] = os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:5173,http://localhost:4173,http://localhost:3000"
    ).split(",")

    # Auth
    JWT_SECRET: str = get_clean_env("JWT_SECRET", "") or ""
    JWT_EXPIRY_MINUTES: int = int(get_clean_env("JWT_EXPIRY_MINUTES", "60") or "60")
    JWT_REMEMBER_EXPIRY_MINUTES: int = int(get_clean_env("JWT_REMEMBER_EXPIRY_MINUTES", "1440") or "1440")
    ENABLE_DEMO_QUICK_LOGIN: bool = (
        get_clean_env("ENABLE_DEMO_QUICK_LOGIN", "false") or "false"
    ).lower() == "true"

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
