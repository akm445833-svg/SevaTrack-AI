"""Transport entities: GTFS bus schedules, stops, trips and rail schedules.

Revision ID: 0012_transport
Revises: 0011_healthcare
Create Date: 2026-11-23 13:00:00

Additive only. Realtime observations are stored in their own table and are only
written by authorised feed adapters; published schedules stay separate.
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012_transport"
down_revision: str | None = "0011_healthcare"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    tables = set(inspector.get_table_names())

    if "transport_operators" not in tables:
        op.create_table(
            "transport_operators",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=160), nullable=False),
            sa.Column("mode", sa.String(length=16), nullable=False, server_default="bus"),
            sa.Column("homepage_url", sa.String(length=500), nullable=True),
            sa.Column("data_source_id", sa.Integer(), nullable=True),
            sa.Column("external_id", sa.String(length=120), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["data_source_id"], ["data_sources.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "uq_transport_operators_name_mode",
            "transport_operators",
            ["name", "mode"],
            unique=True,
        )
        op.create_index(
            "ix_transport_operators_data_source_id", "transport_operators", ["data_source_id"]
        )

    if "bus_stops" not in tables:
        op.create_table(
            "bus_stops",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("facility_id", sa.Integer(), nullable=True),
            sa.Column("name", sa.String(length=200), nullable=False),
            sa.Column("code", sa.String(length=80), nullable=True),
            sa.Column("latitude", sa.Float(), nullable=False),
            sa.Column("longitude", sa.Float(), nullable=False),
            sa.Column("description", sa.String(length=500), nullable=True),
            sa.Column("source_url", sa.String(length=500), nullable=True),
            sa.Column("data_source_id", sa.Integer(), nullable=True),
            sa.Column("external_id", sa.String(length=120), nullable=True),
            sa.Column("verification_status", sa.String(length=20), nullable=False, server_default="unverified"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["facility_id"], ["facilities.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["data_source_id"], ["data_sources.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_bus_stops_name", "bus_stops", ["name"])
        op.create_index("ix_bus_stops_coordinates", "bus_stops", ["latitude", "longitude"])
        op.create_index("uq_bus_stops_code", "bus_stops", ["code"], unique=True)
        op.create_index("ix_bus_stops_facility_id", "bus_stops", ["facility_id"])
        op.create_index("ix_bus_stops_data_source_id", "bus_stops", ["data_source_id"])
        op.create_index(
            "uq_bus_stops_source_external",
            "bus_stops",
            ["data_source_id", "external_id"],
            unique=True,
        )

    if "bus_routes" not in tables:
        op.create_table(
            "bus_routes",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("operator_id", sa.Integer(), nullable=True),
            sa.Column("short_name", sa.String(length=40), nullable=False),
            sa.Column("long_name", sa.String(length=240), nullable=True),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("route_type", sa.String(length=24), nullable=False, server_default="bus"),
            sa.Column("color", sa.String(length=16), nullable=True),
            sa.Column("source_url", sa.String(length=500), nullable=True),
            sa.Column("data_source_id", sa.Integer(), nullable=True),
            sa.Column("external_id", sa.String(length=120), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(
                ["operator_id"], ["transport_operators.id"], ondelete="SET NULL"
            ),
            sa.ForeignKeyConstraint(["data_source_id"], ["data_sources.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_bus_routes_short_name", "bus_routes", ["short_name"])
        op.create_index("ix_bus_routes_operator_id", "bus_routes", ["operator_id"])
        op.create_index("ix_bus_routes_data_source_id", "bus_routes", ["data_source_id"])
        op.create_index(
            "uq_bus_routes_source_external",
            "bus_routes",
            ["data_source_id", "external_id"],
            unique=True,
        )

    if "route_stops" not in tables:
        op.create_table(
            "route_stops",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("route_id", sa.Integer(), nullable=False),
            sa.Column("stop_id", sa.Integer(), nullable=False),
            sa.Column("direction", sa.String(length=16), nullable=False, server_default="outbound"),
            sa.Column("stop_sequence", sa.Integer(), nullable=False),
            sa.Column("distance_km", sa.Float(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["route_id"], ["bus_routes.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["stop_id"], ["bus_stops.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "uq_route_stops_sequence",
            "route_stops",
            ["route_id", "direction", "stop_sequence"],
            unique=True,
        )
        op.create_index("ix_route_stops_route_id", "route_stops", ["route_id"])
        op.create_index("ix_route_stops_stop_id", "route_stops", ["stop_id"])
        op.create_index("ix_route_stops_stop", "route_stops", ["stop_id"])

    if "service_calendars" not in tables:
        op.create_table(
            "service_calendars",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("route_id", sa.Integer(), nullable=False),
            sa.Column("service_id", sa.String(length=80), nullable=False),
            sa.Column("monday", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("tuesday", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("wednesday", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("thursday", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("friday", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("saturday", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("sunday", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("start_date", sa.Date(), nullable=True),
            sa.Column("end_date", sa.Date(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["route_id"], ["bus_routes.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "uq_service_calendars_route_service",
            "service_calendars",
            ["route_id", "service_id"],
            unique=True,
        )
        op.create_index(
            "ix_service_calendars_route_id", "service_calendars", ["route_id"]
        )

    if "bus_trips" not in tables:
        op.create_table(
            "bus_trips",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("route_id", sa.Integer(), nullable=False),
            sa.Column("calendar_id", sa.Integer(), nullable=True),
            sa.Column("external_id", sa.String(length=120), nullable=False),
            sa.Column("headsign", sa.String(length=200), nullable=True),
            sa.Column("direction", sa.String(length=16), nullable=False, server_default="outbound"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["route_id"], ["bus_routes.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(
                ["calendar_id"], ["service_calendars.id"], ondelete="SET NULL"
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "uq_bus_trips_route_external",
            "bus_trips",
            ["route_id", "external_id"],
            unique=True,
        )
        op.create_index("ix_bus_trips_route_id", "bus_trips", ["route_id"])
        op.create_index("ix_bus_trips_calendar_id", "bus_trips", ["calendar_id"])

    if "stop_times" not in tables:
        op.create_table(
            "stop_times",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("trip_id", sa.Integer(), nullable=False),
            sa.Column("stop_id", sa.Integer(), nullable=False),
            sa.Column("stop_sequence", sa.Integer(), nullable=False),
            sa.Column("arrival_time", sa.String(length=8), nullable=True),
            sa.Column("departure_time", sa.String(length=8), nullable=True),
            sa.Column("pickup_type", sa.String(length=24), nullable=True),
            sa.Column("drop_off_type", sa.String(length=24), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["trip_id"], ["bus_trips.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["stop_id"], ["bus_stops.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "uq_stop_times_trip_sequence",
            "stop_times",
            ["trip_id", "stop_sequence"],
            unique=True,
        )
        op.create_index("ix_stop_times_trip_id", "stop_times", ["trip_id"])
        op.create_index("ix_stop_times_stop_id", "stop_times", ["stop_id"])
        op.create_index("ix_stop_times_stop", "stop_times", ["stop_id"])

    if "realtime_observations" not in tables:
        op.create_table(
            "realtime_observations",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("entity_type", sa.String(length=40), nullable=False),
            sa.Column("entity_id", sa.Integer(), nullable=False),
            sa.Column("observed_at", sa.DateTime(), nullable=False),
            sa.Column("latitude", sa.Float(), nullable=True),
            sa.Column("longitude", sa.Float(), nullable=True),
            sa.Column("delay_seconds", sa.Integer(), nullable=True),
            sa.Column("source", sa.String(length=160), nullable=False),
            sa.Column("source_url", sa.String(length=500), nullable=True),
            sa.Column("is_authorized", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("raw_payload", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_realtime_entity_observed",
            "realtime_observations",
            ["entity_type", "entity_id", "observed_at"],
        )

    if "railway_stations" not in tables:
        op.create_table(
            "railway_stations",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("facility_id", sa.Integer(), nullable=True),
            sa.Column("name", sa.String(length=200), nullable=False),
            sa.Column("code", sa.String(length=40), nullable=True),
            sa.Column("latitude", sa.Float(), nullable=False),
            sa.Column("longitude", sa.Float(), nullable=False),
            sa.Column("address", sa.String(length=300), nullable=True),
            sa.Column("source_url", sa.String(length=500), nullable=True),
            sa.Column("data_source_id", sa.Integer(), nullable=True),
            sa.Column("external_id", sa.String(length=120), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["facility_id"], ["facilities.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["data_source_id"], ["data_sources.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_railway_stations_name", "railway_stations", ["name"])
        op.create_index("uq_railway_stations_code", "railway_stations", ["code"], unique=True)
        op.create_index(
            "ix_railway_stations_facility_id", "railway_stations", ["facility_id"]
        )
        op.create_index(
            "ix_railway_stations_data_source_id", "railway_stations", ["data_source_id"]
        )
        op.create_index(
            "uq_railway_stations_source_external",
            "railway_stations",
            ["data_source_id", "external_id"],
            unique=True,
        )

    if "trains" not in tables:
        op.create_table(
            "trains",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("operator_id", sa.Integer(), nullable=True),
            sa.Column("train_number", sa.String(length=20), nullable=False),
            sa.Column("train_name", sa.String(length=200), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("source_url", sa.String(length=500), nullable=True),
            sa.Column("data_source_id", sa.Integer(), nullable=True),
            sa.Column("external_id", sa.String(length=120), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(
                ["operator_id"], ["transport_operators.id"], ondelete="SET NULL"
            ),
            sa.ForeignKeyConstraint(["data_source_id"], ["data_sources.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_trains_number", "trains", ["train_number"])
        op.create_index("ix_trains_operator_id", "trains", ["operator_id"])
        op.create_index("ix_trains_data_source_id", "trains", ["data_source_id"])
        op.create_index(
            "uq_trains_source_external",
            "trains",
            ["data_source_id", "external_id"],
            unique=True,
        )

    if "train_stops" not in tables:
        op.create_table(
            "train_stops",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("train_id", sa.Integer(), nullable=False),
            sa.Column("station_id", sa.Integer(), nullable=False),
            sa.Column("stop_sequence", sa.Integer(), nullable=False),
            sa.Column("arrival_time", sa.String(length=8), nullable=True),
            sa.Column("departure_time", sa.String(length=8), nullable=True),
            sa.Column("day_offset", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("platform", sa.String(length=20), nullable=True),
            sa.Column("distance_km", sa.Float(), nullable=True),
            sa.Column("source_url", sa.String(length=500), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["train_id"], ["trains.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(
                ["station_id"], ["railway_stations.id"], ondelete="CASCADE"
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "uq_train_stops_sequence", "train_stops", ["train_id", "stop_sequence"], unique=True
        )
        op.create_index("ix_train_stops_train_id", "train_stops", ["train_id"])
        op.create_index("ix_train_stops_station_id", "train_stops", ["station_id"])
        op.create_index("ix_train_stops_station", "train_stops", ["station_id"])

    if "train_delay_records" not in tables:
        op.create_table(
            "train_delay_records",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("train_id", sa.Integer(), nullable=False),
            sa.Column("station_id", sa.Integer(), nullable=True),
            sa.Column("recorded_at", sa.DateTime(), nullable=False),
            sa.Column("delay_minutes", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("status_note", sa.String(length=300), nullable=True),
            sa.Column("source", sa.String(length=160), nullable=False),
            sa.Column("source_url", sa.String(length=500), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["train_id"], ["trains.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(
                ["station_id"], ["railway_stations.id"], ondelete="SET NULL"
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_train_delays_train_recorded", "train_delay_records", ["train_id", "recorded_at"]
        )
        op.create_index(
            "ix_train_delay_records_train_id", "train_delay_records", ["train_id"]
        )
        op.create_index(
            "ix_train_delay_records_station_id", "train_delay_records", ["station_id"]
        )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    tables = set(inspector.get_table_names())
    for table in (
        "train_delay_records",
        "train_stops",
        "trains",
        "railway_stations",
        "realtime_observations",
        "stop_times",
        "bus_trips",
        "service_calendars",
        "route_stops",
        "bus_routes",
        "bus_stops",
        "transport_operators",
    ):
        if table in tables:
            op.drop_table(table)
