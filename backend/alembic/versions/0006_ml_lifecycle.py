"""Model lifecycle: registry table and anomaly explanations on snapshots.

Revision ID: 0006_ml_lifecycle
Revises: 0005_auth_security
Create Date: 2026-11-22 22:45:00

Additive migration. Existing prediction rows keep their data; the new
``anomaly_factors`` column is nullable and API responses treat a missing value
as an empty list. The registry is empty until an operator registers a candidate.
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006_ml_lifecycle"
down_revision: str | None = "0005_auth_security"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    tables = set(inspector.get_table_names())

    if "predictions" in tables:
        columns = {column["name"] for column in inspector.get_columns("predictions")}
        if "anomaly_factors" not in columns:
            op.add_column("predictions", sa.Column("anomaly_factors", sa.JSON(), nullable=True))

    if "model_registry" not in tables:
        op.create_table(
            "model_registry",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("version", sa.String(length=60), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="candidate"),
            sa.Column("trained_at", sa.DateTime(), nullable=True),
            sa.Column("dataset_version", sa.String(length=60), nullable=True),
            sa.Column("dataset_sha256", sa.String(length=64), nullable=True),
            sa.Column("artifact_path", sa.String(length=255), nullable=False),
            sa.Column("metrics", sa.JSON(), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("approved_by_id", sa.Integer(), nullable=True),
            sa.Column("approved_at", sa.DateTime(), nullable=True),
            sa.Column("activated_at", sa.DateTime(), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default="0"),
            sa.ForeignKeyConstraint(["approved_by_id"], ["users.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_model_registry_version", "model_registry", ["version"], unique=True)
        op.create_index("ix_model_registry_status", "model_registry", ["status"])
        op.create_index("ix_model_registry_is_active", "model_registry", ["is_active"])


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    tables = set(inspector.get_table_names())
    if "model_registry" in tables:
        op.drop_table("model_registry")
    if "predictions" in tables:
        columns = {column["name"] for column in inspector.get_columns("predictions")}
        if "anomaly_factors" in columns:
            op.drop_column("predictions", "anomaly_factors")
