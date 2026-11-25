"""One-off database seeding CLI.

Usage (from the repository root):
    python backend/scripts/seed_database.py --generate
    python backend/scripts/seed_database.py            # seed existing CSVs
    python backend/scripts/seed_database.py --reset    # wipe facility data and reseed
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.core.validation import validate_environment  # noqa: E402
from app.database.session import SessionLocal, init_db  # noqa: E402
from app.services.seed import dataset_available, seed_database  # noqa: E402


def _generate_dataset() -> None:
    script = ROOT_DIR / "ml" / "generate_dataset.py"
    print(f"Generating synthetic dataset via {script} ...")
    subprocess.run([sys.executable, str(script)], check=True, cwd=str(ROOT_DIR))


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the SevaTrack AI database")
    parser.add_argument("--generate", action="store_true", help="Generate the CSV dataset if missing")
    parser.add_argument("--reset", action="store_true", help="Delete existing facility data first")
    args = parser.parse_args()

    # This CLI is for local/demo databases; production data is loaded only
    # through an explicitly reviewed import workflow.
    settings = get_settings()
    if settings.is_production:
        raise SystemExit(
            "Refusing to seed a production database. Use the reviewed import "
            "workflow for approved production data changes."
        )
    report = validate_environment(settings)
    if report.errors:
        raise SystemExit(
            "Refusing to seed: unsafe configuration:\n- " + "\n- ".join(report.errors)
        )

    if not dataset_available():
        if args.generate:
            _generate_dataset()
        else:
            raise SystemExit(
                "Dataset CSVs are missing. Re-run with --generate or run "
                "`python ml/generate_dataset.py` first."
            )

    init_db()
    db = SessionLocal()
    try:
        result = seed_database(db, reset=args.reset)
    finally:
        db.close()

    print("Seed result:")
    for key, value in result.items():
        print(f"  {key}: {value}")


if __name__ == "__main__":
    main()
