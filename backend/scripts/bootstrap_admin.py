"""Create the bootstrap administrator without loading demo data.

Usage (from the repository root):

    python backend/scripts/bootstrap_admin.py

The email, display name and password are read from ADMIN_EMAIL, ADMIN_NAME and
ADMIN_PASSWORD. The password is never echoed. If an account with that email
already exists it is left untouched, so this command is safe to rerun and can
never reset or relabel an existing administrator.

Production databases must already have the schema applied with
``alembic upgrade head``; this script does not create tables outside development.
"""
from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.core.validation import validate_environment  # noqa: E402
from app.database.session import SessionLocal, init_db  # noqa: E402
from app.services.seed import ensure_admin  # noqa: E402


def main() -> None:
    settings = get_settings()
    report = validate_environment(settings)
    if report.errors:
        raise SystemExit(
            "Refusing to create an administrator: unsafe configuration:\n- "
            + "\n- ".join(report.errors)
        )

    if not settings.admin_email.strip() or not settings.admin_password:
        raise SystemExit("ADMIN_EMAIL and ADMIN_PASSWORD must both be set")

    init_db()
    db = SessionLocal()
    try:
        created = ensure_admin(db)
    finally:
        db.close()

    if created:
        print(f"Administrator {settings.admin_email} created.")
        print("Store ADMIN_PASSWORD securely and rotate it after first sign-in.")
    else:
        print(
            f"Administrator {settings.admin_email} already exists; nothing was changed."
        )


if __name__ == "__main__":
    main()
