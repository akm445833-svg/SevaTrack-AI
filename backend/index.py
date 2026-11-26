"""Vercel Python entrypoint for the SevaTrack AI FastAPI application.

Vercel's Python runtime loads the top-level ``app`` object from this file. The
entrypoint lives at the service root (``backend/``) so that directory is on
``sys.path`` and the existing ``app`` package imports unchanged.
"""
from app.main import app

__all__ = ["app"]
