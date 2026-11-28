"""
backend/app/core/env.py — Project-root-aware .env loader without external dependencies.
"""
from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]


def strip_env_value(raw: str) -> str:
    """Trim surrounding whitespace and matching outer quotes from env values."""
    val = raw.strip()
    if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
        val = val[1:-1].strip()
    return val


def load_project_env(env_path: Path | None = None, override: bool = False) -> Path | None:
    """Load key=value pairs from .env at project root into os.environ."""
    target = env_path or (PROJECT_ROOT / ".env")
    if not target.exists():
        return None

    for line in target.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("export "):
            stripped = stripped[7:].strip()
        if "=" not in stripped:
            continue
        key, raw_val = stripped.split("=", 1)
        key = key.strip()
        if not key:
            continue
        val = strip_env_value(raw_val)
        if override or key not in os.environ:
            os.environ[key] = val
    return target


def get_clean_env(key: str, default: str | None = None) -> str | None:
    """Read an environment variable with whitespace and matching outer quotes stripped."""
    val = os.getenv(key)
    if val is None:
        return default
    cleaned = strip_env_value(val)
    return cleaned if cleaned else default
