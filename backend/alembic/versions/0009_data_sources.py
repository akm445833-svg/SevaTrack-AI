"""Data-source registry and facility source linkage.

Revision ID: 0009_data_sources
Revises: 0008_notification_delivery
Create Date: 2026-11-23 10:00:00

Additive only: a new registry table plus nullable provenance columns on
facilities. Existing rows keep NULL source linkage and are never rewritten.
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009_data_sources"
down_revision: str | None = "0008_notification_delivery"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FACILITY_COLUMNS: tuple[tuple[str, sa.types.TypeEngine], ...] = (
    ("data_source_id", sa.Integer()),
    ("external_id", sa.String(length=120)),
    ("last_synced_at", sa.DateTime()),
    ("service_domain", sa.String(length=40)),
    ("contact_phone", sa.String(length=40)),
    ("contact_email", sa.String(length=200)),
    ("contact_website", sa.String(length=500)),
)

SOURCE_COLUMNS: tuple[tuple[str, sa.types.TypeEngine], ...] = (
    ("source_type", sa.String(length=40)),
    ("api_endpoint", sa.String(length=500)),
    ("terms_url", sa.String(length=500)),
    ("terms_notes", sa.String(length=500)),
    ("updated_by_id", sa.Integer()),
)


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    existing_tables = set(inspector.get_table_names())

    if "data_sources" not in existing_tables:
        op.create_table(
            "data_sources",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=150), nullable=False),
            sa.Column(
                "kind", sa.String(length=24), nullable=False, server_default="open_data"
            ),
            sa.Column("provider", sa.String(length=120), nullable=False, server_default=""),
            sa.Column("homepage_url", sa.String(length=500), nullable=True),
            sa.Column("license_name", sa.String(length=120), nullable=True),
            sa.Column("license_url", sa.String(length=500), nullable=True),
            sa.Column("attribution", sa.String(length=300), nullable=True),
            sa.Column(
                "is_authorized", sa.Boolean(), nullable=False, server_default=sa.false()
            ),
            sa.Column("authorization_notes", sa.String(length=500), nullable=True),
            sa.Column("last_sync_at", sa.DateTime(), nullable=True),
            sa.Column("last_sync_status", sa.String(length=20), nullable=True),
            sa.Column("last_sync_message", sa.String(length=500), nullable=True),
            sa.Column("last_sync_count", sa.Integer(), nullable=True),
            sa.Column("created_by_id", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("uq_data_sources_name", "data_sources", ["name"], unique=True)
        op.create_index("ix_data_sources_kind", "data_sources", ["kind"])
        op.create_index("ix_data_sources_created_by_id", "data_sources", ["created_by_id"])

    inspector = sa.inspect(op.get_bind())
    if "data_sources" in set(inspector.get_table_names()):
        source_columns = {
            column["name"] for column in inspector.get_columns("data_sources")
        }
        for name, column_type in SOURCE_COLUMNS:
            if name not in source_columns:
                op.add_column(
                    "data_sources", sa.Column(name, column_type, nullable=True)
                )
        source_indexes = {
            index["name"] for index in inspector.get_indexes("data_sources")
        }
        if "ix_data_sources_updated_by_id" not in source_indexes:
            op.create_index(
                "ix_data_sources_updated_by_id", "data_sources", ["updated_by_id"]
            )
        if op.get_bind().dialect.name == "postgresql":
            source_fks = {
                fk["name"]
                for fk in inspector.get_foreign_keys("data_sources")
                if fk.get("name")
            }
            if "fk_data_sources_updated_by" not in source_fks:
                op.create_foreign_key(
                    "fk_data_sources_updated_by",
                    "data_sources",
                    "users",
                    ["updated_by_id"],
                    ["id"],
                    ondelete="SET NULL",
                )

    if "import_runs" not in set(inspector.get_table_names()):
        op.create_table(
            "import_runs",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("data_source_id", sa.Integer(), nullable=True),
            sa.Column("kind", sa.String(length=40), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False),
            sa.Column("filename", sa.String(length=255), nullable=True),
            sa.Column("total_rows", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("accepted", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("duplicates", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("rejected", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("message", sa.String(length=500), nullable=True),
            sa.Column("issues", sa.Text(), nullable=True),
            sa.Column("created_by_id", sa.Integer(), nullable=True),
            sa.Column("started_at", sa.DateTime(), nullable=False),
            sa.Column("finished_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(
                ["data_source_id"], ["data_sources.id"], ondelete="SET NULL"
            ),
            sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_import_runs_source_created",
            "import_runs",
            ["data_source_id", "created_at"],
        )
        op.create_index("ix_import_runs_status", "import_runs", ["status"])
        op.create_index(
            "ix_import_runs_data_source_id", "import_runs", ["data_source_id"]
        )
        op.create_index(
            "ix_import_runs_created_by_id", "import_runs", ["created_by_id"]
        )

    existing_columns = {column["name"] for column in inspector.get_columns("facilities")}
    for name, column_type in FACILITY_COLUMNS:
        if name not in existing_columns:
            op.add_column("facilities", sa.Column(name, column_type, nullable=True))

    inspector = sa.inspect(op.get_bind())
    existing_columns = {column["name"] for column in inspector.get_columns("facilities")}

    existing_indexes = {index["name"] for index in inspector.get_indexes("facilities")}
    if "ix_facilities_data_source_id" not in existing_indexes:
        op.create_index("ix_facilities_data_source_id", "facilities", ["data_source_id"])
    if "uq_facilities_source_external" not in existing_indexes:
        op.create_index(
            "uq_facilities_source_external",
            "facilities",
            ["data_source_id", "external_id"],
            unique=True,
        )

    if op.get_bind().dialect.name == "postgresql":
        foreign_keys = {
            fk["name"] for fk in inspector.get_foreign_keys("facilities") if fk.get("name")
        }
        if "fk_facilities_data_source" not in foreign_keys:
            op.create_foreign_key(
                "fk_facilities_data_source",
                "facilities",
                "data_sources",
                ["data_source_id"],
                ["id"],
                ondelete="SET NULL",
            )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "import_runs" in set(inspector.get_table_names()):
        op.drop_table("import_runs")

    if op.get_bind().dialect.name == "postgresql":
        foreign_keys = {
            fk["name"] for fk in inspector.get_foreign_keys("data_sources") if fk.get("name")
        }
        if "fk_data_sources_updated_by" in foreign_keys:
            op.drop_constraint(
                "fk_data_sources_updated_by", "data_sources", type_="foreignkey"
            )
    if "data_sources" in set(inspector.get_table_names()):
        source_indexes = {
            index["name"] for index in inspector.get_indexes("data_sources")
        }
        if "ix_data_sources_updated_by_id" in source_indexes:
            op.drop_index("ix_data_sources_updated_by_id", table_name="data_sources")
        source_columns = {
            column["name"] for column in inspector.get_columns("data_sources")
        }
        for name, _ in reversed(SOURCE_COLUMNS):
            if name in source_columns:
                op.drop_column("data_sources", name)

    if op.get_bind().dialect.name == "postgresql":
        foreign_keys = {
            fk["name"] for fk in inspector.get_foreign_keys("facilities") if fk.get("name")
        }
        if "fk_facilities_data_source" in foreign_keys:
            op.drop_constraint("fk_facilities_data_source", "facilities", type_="foreignkey")

    existing_indexes = {index["name"] for index in inspector.get_indexes("facilities")}
    if "uq_facilities_source_external" in existing_indexes:
        op.drop_index("uq_facilities_source_external", table_name="facilities")
    if "ix_facilities_data_source_id" in existing_indexes:
        op.drop_index("ix_facilities_data_source_id", table_name="facilities")

    existing_columns = {column["name"] for column in inspector.get_columns("facilities")}
    for name, _ in reversed(FACILITY_COLUMNS):
        if name in existing_columns:
            op.drop_column("facilities", name)

    if "data_sources" in set(inspector.get_table_names()):
        op.drop_table("data_sources")
