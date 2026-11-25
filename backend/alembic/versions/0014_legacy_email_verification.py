"""Grandfather accounts that existed before signup verification is required.

Revision ID: 0014_legacy_email_verification
Revises: 0013_transport_provenance
"""
from __future__ import annotations

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0014_legacy_email_verification"
down_revision: str | None = "0013_transport_provenance"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "users" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("users")}
    if {"email_verified_at", "created_at"}.issubset(columns):
        op.execute(
            sa.text(
                "UPDATE users SET email_verified_at = created_at "
                "WHERE email_verified_at IS NULL"
            )
        )


def downgrade() -> None:
    # Existing accounts must remain accessible; this data backfill is intentional.
    pass
