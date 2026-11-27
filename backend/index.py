"""Vercel Python entrypoint for the SevaTrack AI FastAPI application.

Vercel's Python runtime loads the top-level ``app`` object from this file. The
entrypoint lives at the service root (``backend/``) so that directory is on
``sys.path`` and the existing ``app`` package imports unchanged; the explicit
insert keeps that true even if the builder starts from another directory.
"""
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app  # noqa: E402  (path setup must run first)

__all__ = ["app"]
