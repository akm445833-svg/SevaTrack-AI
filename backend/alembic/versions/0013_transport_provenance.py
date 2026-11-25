"""Transport city, mode and import provenance fields.

Revision ID: 0013_transport_provenance
Revises: 0012_transport
Create Date: 2026-11-24 12:00:00

Additive only. Existing transport rows keep their values and receive explicit
unverified/default state so imports from OpenStreetMap remain distinguishable
from authorised GTFS schedules.
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013_transport_provenance"
down_revision: str | None = "0012_transport"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COLUMNS: dict[str, tuple[tuple[str, sa.types.TypeEngine], ...]] = {
    "bus_stops": (
        ("city", sa.String(length=120)),
        ("mode", sa.String(length=16)),
        ("last_synced_at", sa.DateTime()),
    ),
    "bus_routes": (
        ("city", sa.String(length=120)),
        ("last_synced_at", sa.DateTime()),
    ),
    "railway_stations": (
        ("city", sa.String(length=120)),
        ("verification_status", sa.String(length=20)),
        ("last_synced_at", sa.DateTime()),
    ),
}


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    tables = set(inspector.get_table_names())
    defaults = {
        "city": "",
        "mode": "bus",
        "verification_status": "unverified",
    }
    for table, additions in COLUMNS.items():
        if table not in tables:
            continue
        existing = {column["name"] for column in inspector.get_columns(table)}
        for name, column_type in additions:
            if name in existing:
                continue
            default = defaults.get(name)
            op.add_column(
                table,
                sa.Column(
                    name,
                    column_type,
                    nullable=False if default is not None else True,
                    server_default=default,
                ),
            )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    tables = set(inspector.get_table_names())
    for table, additions in COLUMNS.items():
        if table not in tables:
            continue
        existing = {column["name"] for column in inspector.get_columns(table)}
        for name, _ in reversed(additions):
            if name in existing:
                op.drop_column(table, name)
