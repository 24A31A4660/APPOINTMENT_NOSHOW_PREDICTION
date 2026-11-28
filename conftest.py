"""conftest.py — shared pytest configuration"""
import sys
from pathlib import Path

# Ensure the project root is on PYTHONPATH so 'ml' and 'backend' are importable
sys.path.insert(0, str(Path(__file__).parent))
