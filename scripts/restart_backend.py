"""Restart the ASKAI backend on this computer (after a code or key change).

Run it in a terminal:   py scripts\\restart_backend.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from use_openrouter import restart_backend  # noqa: E402

sys.exit(0 if restart_backend() else 1)
