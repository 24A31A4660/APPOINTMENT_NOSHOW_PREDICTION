"""
scripts/start_backend.py — Start the FastAPI backend server.
Usage: python scripts/start_backend.py
"""
import subprocess
import sys

subprocess.run([
    sys.executable, "-m", "uvicorn",
    "backend.main:app",
    "--reload",
    "--host", "0.0.0.0",
    "--port", "8000",
    "--log-level", "info",
])
