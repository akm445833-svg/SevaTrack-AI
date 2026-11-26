"""Read-only schema revision diagnostics.

Deployments apply schema changes only through Alembic. These helpers expose the
revision stamped in the database and the revision this code base expects, so a
mismatch (the "Can't locate revision" class of failure) is visible in ``/health``
and in startup logs without ever writing to a production database.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text

from app.database.session import engine

BACKEND_DIR = Path(__file__).resolve().parents[2]


@lru_cache(maxsize=1)
def expected_revision() -> str | None:
    """The single Alembic head described by the migration files in this code."""
    try:
        config = Config(str(BACKEND_DIR / "alembic.ini"))
        config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
        heads = ScriptDirectory.from_config(config).get_heads()
    except Exception:  # pragma: no cover - damaged/removed migration directory
        return None
    return heads[0] if len(heads) == 1 else None


def current_revision() -> dict:
    """Read ``alembic_version`` without modifying anything."""
    expected = expected_revision()
    try:
        with engine.connect() as connection:
            row = connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).first()
    except Exception as exc:  # pragma: no cover - depends on deployment state
        message = str(exc).splitlines()[0][:200] if str(exc) else type(exc).__name__
        return {
            "status": "unavailable",
            "revision": None,
            "expected": expected,
            "error": message,
        }
    if row is None:
        return {"status": "not_applied", "revision": None, "expected": expected}
    revision = row[0]
    return {
        "status": "current" if revision == expected else "mismatch",
        "revision": revision,
        "expected": expected,
    }
