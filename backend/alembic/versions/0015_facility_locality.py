"""Optional source-provided locality and PIN code for facilities.

Revision ID: 0015_facility_locality
Revises: 0014_legacy_email_verification
Create Date: 2026-11-25 00:00:00

Additive only. Columns remain nullable; values are populated only when the
upstream source explicitly provides them. A city-level PIN is never inferred.
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0015_facility_locality"
down_revision: str | None = "0014_legacy_email_verification"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COLUMNS = (
    ("locality", sa.String(length=120)),
    ("postal_code", sa.String(length=12)),
)


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "facilities" not in inspector.get_table_names():
        return
    existing = {column["name"] for column in inspector.get_columns("facilities")}
    for name, column_type in COLUMNS:
        if name not in existing:
            op.add_column("facilities", sa.Column(name, column_type, nullable=True))


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "facilities" not in inspector.get_table_names():
        return
    existing = {column["name"] for column in inspector.get_columns("facilities")}
    for name, _ in reversed(COLUMNS):
        if name in existing:
            op.drop_column("facilities", name)
