"""
scripts/seed_users.py — Backwards-compatible wrapper for scripts.seed_demo_users.
"""
from __future__ import annotations

from scripts.seed_demo_users import main

if __name__ == "__main__":
    raise SystemExit(main())
