"""Track successful delivery of one-time auth emails.

Revision ID: 0016_auth_token_delivery
Revises: 0015_facility_locality
Create Date: 2026-11-25 00:10:00

Additive only. ``delivered_at`` stays NULL for tokens that were generated but
never accepted by an email provider, so delivery status is never overstated and
a failed send can be retried immediately.
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0016_auth_token_delivery"
down_revision: str | None = "0015_facility_locality"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "auth_tokens" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("auth_tokens")}
    if "delivered_at" not in columns:
        op.add_column(
            "auth_tokens", sa.Column("delivered_at", sa.DateTime(), nullable=True)
        )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "auth_tokens" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("auth_tokens")}
    if "delivered_at" in columns:
        op.drop_column("auth_tokens", "delivered_at")
