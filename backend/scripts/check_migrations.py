"""Validate the Alembic revision graph and compare it with a database.

Read-only: this script never upgrades, downgrades, stamps or writes. Use it before
pushing a release and again before any authorised production migration, so a
revision mismatch is caught while it is still a cheap fix.

Usage (from the repository root):

    python backend/scripts/check_migrations.py
    python backend/scripts/check_migrations.py --database-url "$DATABASE_URL"

Exit codes:
    0  revision graph is a single linear head and the database (when checked)
       is exactly at that head, or has no alembic_version yet
    1  the graph is broken or the database revision is unknown/stale

A database that reports a revision missing from this checkout is the exact
condition behind ``Can't locate revision identified by '<rev>'``. The remedy is
to deploy the commit that contains that migration file (never stamp or edit the
production database), so this script names it explicitly.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from alembic.config import Config  # noqa: E402
from alembic.script import ScriptDirectory  # noqa: E402


def load_script() -> ScriptDirectory:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    return ScriptDirectory.from_config(config)


def check_graph(script: ScriptDirectory) -> list[str]:
    problems: list[str] = []
    revisions = {revision.revision: revision for revision in script.walk_revisions()}
    if not revisions:
        problems.append("no migration revisions were found in backend/alembic/versions")
        return problems

    heads = script.get_heads()
    if len(heads) != 1:
        problems.append(
            "expected exactly one migration head, found "
            + (", ".join(sorted(heads)) if heads else "none")
            + " (multiple heads make 'upgrade head' ambiguous)"
        )

    for revision in revisions.values():
        parent = revision.down_revision
        parents = parent if isinstance(parent, (tuple, list)) else [parent]
        for candidate in parents:
            if candidate and candidate not in revisions:
                problems.append(
                    f"{revision.revision} revises unknown revision {candidate!r}"
                )

    # Every revision must be reachable from the head(s) by walking parents.
    reachable: set[str] = set()
    for head in heads:
        for revision in script.walk_revisions(base="base", head=head):
            reachable.add(revision.revision)
    missing = set(revisions) - reachable
    if missing:
        problems.append(
            "revisions are not connected to a head: " + ", ".join(sorted(missing))
        )
    return problems


def check_database(url: str, heads: list[str], revisions: set[str]) -> list[str]:
    from sqlalchemy import create_engine, text
    from sqlalchemy.exc import SQLAlchemyError

    normalized = url
    if normalized.startswith("postgres://"):
        normalized = normalized.replace("postgres://", "postgresql+psycopg2://", 1)
    elif normalized.startswith("postgresql://"):
        normalized = normalized.replace("postgresql://", "postgresql+psycopg2://", 1)
    engine = create_engine(normalized, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            try:
                row = connection.execute(
                    text("SELECT version_num FROM alembic_version")
                ).first()
            except SQLAlchemyError:
                print(
                    "database: no alembic_version table; the schema has not been "
                    "migrated yet"
                )
                return []
    except SQLAlchemyError as exc:
        return [f"cannot connect to the database: {str(exc).splitlines()[0]}"]
    finally:
        engine.dispose()

    if row is None:
        print("database: alembic_version is empty; the schema has not been migrated yet")
        return []

    revision = row[0]
    if revision not in revisions:
        return [
            f"database is stamped {revision!r}, which is not a migration in this "
            "checkout. Deploy the commit that contains that migration file; never "
            "stamp, edit or downgrade the production database."
        ]
    if revision not in heads:
        return [
            f"database is at {revision!r} but this release expects "
            f"{', '.join(heads)}; run the authorised 'alembic upgrade head' with "
            "this exact commit"
        ]
    print(f"database: at {revision} (head)")
    return []


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database-url",
        default=None,
        help="Read the alembic_version revision from this database (read-only).",
    )
    args = parser.parse_args()

    script = load_script()
    problems = check_graph(script)
    heads = script.get_heads()
    revisions = {revision.revision for revision in script.walk_revisions()}
    if not problems:
        print(f"revision graph: single head {heads[0]}")

    if args.database_url:
        problems.extend(check_database(args.database_url, heads, revisions))

    if problems:
        for problem in problems:
            print(f"ERROR: {problem}", file=sys.stderr)
        return 1
    print("migrations OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
