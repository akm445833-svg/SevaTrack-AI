"""Notification preferences, email outbox and facility watches.

Revision ID: 0008_notification_delivery
Revises: 0007_notifications
Create Date: 2026-11-22 23:55:00

Additive migration: each table is created only when missing so databases built
through init_db() can upgrade safely.
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008_notification_delivery"
down_revision: str | None = "0007_notifications"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    tables = set(inspector.get_table_names())

    if "notification_preferences" not in tables:
        op.create_table(
            "notification_preferences",
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("in_app_enabled", sa.Boolean(), nullable=False, server_default="1"),
            sa.Column("email_enabled", sa.Boolean(), nullable=False, server_default="0"),
            sa.Column("muted_categories", sa.JSON(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("user_id"),
        )

    if "email_outbox" not in tables:
        op.create_table(
            "email_outbox",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("notification_id", sa.Integer(), nullable=True),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("recipient_email", sa.String(length=255), nullable=False),
            sa.Column("subject", sa.String(length=255), nullable=False),
            sa.Column("body", sa.Text(), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
            sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="3"),
            sa.Column("last_error", sa.Text(), nullable=True),
            sa.Column("next_attempt_at", sa.DateTime(), nullable=True),
            sa.Column("sent_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(
                ["notification_id"], ["notifications.id"], ondelete="SET NULL"
            ),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_email_outbox_notification_id", "email_outbox", ["notification_id"])
        op.create_index("ix_email_outbox_status", "email_outbox", ["status"])
        op.create_index(
            "ix_email_outbox_status_next", "email_outbox", ["status", "next_attempt_at"]
        )
        op.create_index(
            "ix_email_outbox_user_created", "email_outbox", ["user_id", "created_at"]
        )

    if "facility_watches" not in tables:
        op.create_table(
            "facility_watches",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("facility_id", sa.Integer(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["facility_id"], ["facilities.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint(
                "user_id", "facility_id", name="uq_facility_watches_user_facility"
            ),
        )
        op.create_index("ix_facility_watches_user_id", "facility_watches", ["user_id"])
        op.create_index("ix_facility_watches_facility_id", "facility_watches", ["facility_id"])


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    tables = set(inspector.get_table_names())
    if "facility_watches" in tables:
        op.drop_table("facility_watches")
    if "email_outbox" in tables:
        op.drop_table("email_outbox")
    if "notification_preferences" in tables:
        op.drop_table("notification_preferences")
