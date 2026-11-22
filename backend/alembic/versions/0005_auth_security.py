"""Authentication hardening: account security fields, sessions and audit trail.

Revision ID: 0005_auth_security
Revises: 0004_facility_images
Create Date: 2026-11-22 22:30:00

Additive migration. Existing users keep their accounts and passwords; the new
columns default to safe values (no lock, version 0). Refresh tokens, one-time
auth tokens, login attempts and the append-only audit log live in new tables.
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_auth_security"
down_revision: str | None = "0004_facility_images"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

USER_COLUMNS: list[sa.Column] = [
    sa.Column("email_verified_at", sa.DateTime(), nullable=True),
    sa.Column("last_login_at", sa.DateTime(), nullable=True),
    sa.Column(
        "failed_login_attempts", sa.Integer(), nullable=False, server_default="0"
    ),
    sa.Column("locked_until", sa.DateTime(), nullable=True),
    sa.Column("disabled_at", sa.DateTime(), nullable=True),
    sa.Column("token_version", sa.Integer(), nullable=False, server_default="0"),
]


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    existing_tables = set(inspector.get_table_names())

    if "users" in existing_tables:
        existing_columns = {column["name"] for column in inspector.get_columns("users")}
        for column in USER_COLUMNS:
            if column.name not in existing_columns:
                op.add_column("users", column)

    if "auth_tokens" not in existing_tables:
        _create_auth_tokens()
    if "refresh_tokens" not in existing_tables:
        _create_refresh_tokens()
    if "login_attempts" not in existing_tables:
        _create_login_attempts()
    if "audit_logs" not in existing_tables:
        _create_audit_logs()


def _create_auth_tokens() -> None:
    op.create_table(
        "auth_tokens",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("purpose", sa.String(length=30), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("used_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_auth_tokens_user_id", "auth_tokens", ["user_id"])
    op.create_index(
        "uq_auth_tokens_token_hash", "auth_tokens", ["token_hash"], unique=True
    )
    op.create_index(
        "ix_auth_tokens_user_purpose", "auth_tokens", ["user_id", "purpose"]
    )


def _create_refresh_tokens() -> None:
    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("family_id", sa.String(length=64), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        sa.Column("replaced_by_id", sa.Integer(), nullable=True),
        sa.Column("user_agent", sa.String(length=200), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])
    op.create_index("ix_refresh_tokens_family_id", "refresh_tokens", ["family_id"])
    op.create_index(
        "uq_refresh_tokens_token_hash", "refresh_tokens", ["token_hash"], unique=True
    )


def _create_login_attempts() -> None:
    op.create_table(
        "login_attempts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=200), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("success", sa.Boolean(), nullable=False),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_login_attempts_user_id", "login_attempts", ["user_id"])
    op.create_index(
        "ix_login_attempts_email_created", "login_attempts", ["email", "created_at"]
    )
    op.create_index("ix_login_attempts_created_at", "login_attempts", ["created_at"])


def _create_audit_logs() -> None:
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("actor_id", sa.Integer(), nullable=True),
        sa.Column("actor_email", sa.String(length=200), nullable=True),
        sa.Column("actor_role", sa.String(length=20), nullable=True),
        sa.Column("action", sa.String(length=60), nullable=False),
        sa.Column("target_type", sa.String(length=40), nullable=True),
        sa.Column("target_id", sa.String(length=40), nullable=True),
        sa.Column("detail", sa.String(length=1000), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_logs_actor_id", "audit_logs", ["actor_id"])
    op.create_index(
        "ix_audit_logs_action_created", "audit_logs", ["action", "created_at"]
    )
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])


def downgrade() -> None:
    existing_tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "audit_logs" in existing_tables:
        op.drop_table("audit_logs")
    if "login_attempts" in existing_tables:
        op.drop_table("login_attempts")
    if "refresh_tokens" in existing_tables:
        op.drop_table("refresh_tokens")
    if "auth_tokens" in existing_tables:
        op.drop_table("auth_tokens")
    if "users" in existing_tables:
        with op.batch_alter_table("users") as batch:
            for column in USER_COLUMNS:
                batch.drop_column(column.name)
