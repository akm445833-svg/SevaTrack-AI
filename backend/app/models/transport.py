"""Bus and rail transport entities.

GTFS-style tables model published schedules. Realtime observations are stored
separately and are only created from authorised feeds; the absence of rows is
surfaced to clients as an explicit unavailable state, never as invented ETAs.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.utils.dates import utcnow

if TYPE_CHECKING:
    from app.models.data_source import DataSource
    from app.models.facility import Facility


class TransportOperator(Base):
    __tablename__ = "transport_operators"
    __table_args__ = (
        Index("uq_transport_operators_name_mode", "name", "mode", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    mode: Mapped[str] = mapped_column(String(16), nullable=False, default="bus")
    homepage_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    data_source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True, index=True
    )
    external_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    data_source: Mapped["DataSource | None"] = relationship(foreign_keys=[data_source_id])
    bus_routes: Mapped[list["BusRoute"]] = relationship(back_populates="operator")
    trains: Mapped[list["Train"]] = relationship(back_populates="operator")


class BusStop(Base):
    __tablename__ = "bus_stops"
    __table_args__ = (
        Index("ix_bus_stops_name", "name"),
        Index("ix_bus_stops_coordinates", "latitude", "longitude"),
        Index("uq_bus_stops_source_external", "data_source_id", "external_id", unique=True),
        Index("uq_bus_stops_code", "code", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    facility_id: Mapped[int | None] = mapped_column(
        ForeignKey("facilities.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    city: Mapped[str] = mapped_column(String(120), nullable=False, default="", server_default="")
    mode: Mapped[str] = mapped_column(String(16), nullable=False, default="bus", server_default="bus")
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    data_source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True, index=True
    )
    external_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="unverified", server_default="unverified"
    )
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    facility: Mapped["Facility | None"] = relationship(foreign_keys=[facility_id])
    data_source: Mapped["DataSource | None"] = relationship(foreign_keys=[data_source_id])
    route_stops: Mapped[list["RouteStop"]] = relationship(
        back_populates="stop", cascade="all, delete-orphan", passive_deletes=True
    )


class BusRoute(Base):
    __tablename__ = "bus_routes"
    __table_args__ = (
        Index("ix_bus_routes_short_name", "short_name"),
        Index("uq_bus_routes_source_external", "data_source_id", "external_id", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    operator_id: Mapped[int | None] = mapped_column(
        ForeignKey("transport_operators.id", ondelete="SET NULL"), nullable=True, index=True
    )
    short_name: Mapped[str] = mapped_column(String(40), nullable=False)
    long_name: Mapped[str | None] = mapped_column(String(240), nullable=True)
    city: Mapped[str] = mapped_column(String(120), nullable=False, default="", server_default="")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    route_type: Mapped[str] = mapped_column(
        String(24), nullable=False, default="bus", server_default="bus"
    )
    color: Mapped[str | None] = mapped_column(String(16), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    data_source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True, index=True
    )
    external_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="1"
    )
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    operator: Mapped["TransportOperator | None"] = relationship(back_populates="bus_routes")
    data_source: Mapped["DataSource | None"] = relationship(foreign_keys=[data_source_id])
    stops: Mapped[list["RouteStop"]] = relationship(
        back_populates="route",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="RouteStop.stop_sequence",
    )
    calendars: Mapped[list["ServiceCalendar"]] = relationship(
        back_populates="route", cascade="all, delete-orphan", passive_deletes=True
    )
    trips: Mapped[list["Trip"]] = relationship(
        back_populates="route", cascade="all, delete-orphan", passive_deletes=True
    )


class RouteStop(Base):
    __tablename__ = "route_stops"
    __table_args__ = (
        Index("uq_route_stops_sequence", "route_id", "direction", "stop_sequence", unique=True),
        Index("ix_route_stops_stop", "stop_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    route_id: Mapped[int] = mapped_column(
        ForeignKey("bus_routes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stop_id: Mapped[int] = mapped_column(
        ForeignKey("bus_stops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    direction: Mapped[str] = mapped_column(
        String(16), nullable=False, default="outbound", server_default="outbound"
    )
    stop_sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    distance_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    route: Mapped["BusRoute"] = relationship(back_populates="stops")
    stop: Mapped["BusStop"] = relationship(back_populates="route_stops")


class ServiceCalendar(Base):
    __tablename__ = "service_calendars"
    __table_args__ = (
        Index("uq_service_calendars_route_service", "route_id", "service_id", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    route_id: Mapped[int] = mapped_column(
        ForeignKey("bus_routes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    service_id: Mapped[str] = mapped_column(String(80), nullable=False)
    monday: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    tuesday: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    wednesday: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    thursday: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    friday: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    saturday: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sunday: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    route: Mapped["BusRoute"] = relationship(back_populates="calendars")
    trips: Mapped[list["Trip"]] = relationship(back_populates="calendar")


class Trip(Base):
    __tablename__ = "bus_trips"
    __table_args__ = (
        Index("uq_bus_trips_route_external", "route_id", "external_id", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    route_id: Mapped[int] = mapped_column(
        ForeignKey("bus_routes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    calendar_id: Mapped[int | None] = mapped_column(
        ForeignKey("service_calendars.id", ondelete="SET NULL"), nullable=True, index=True
    )
    external_id: Mapped[str] = mapped_column(String(120), nullable=False)
    headsign: Mapped[str | None] = mapped_column(String(200), nullable=True)
    direction: Mapped[str] = mapped_column(
        String(16), nullable=False, default="outbound", server_default="outbound"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    route: Mapped["BusRoute"] = relationship(back_populates="trips")
    calendar: Mapped["ServiceCalendar | None"] = relationship(back_populates="trips")
    stop_times: Mapped[list["StopTime"]] = relationship(
        back_populates="trip",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="StopTime.stop_sequence",
    )


class StopTime(Base):
    __tablename__ = "stop_times"
    __table_args__ = (
        Index("uq_stop_times_trip_sequence", "trip_id", "stop_sequence", unique=True),
        Index("ix_stop_times_stop", "stop_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    trip_id: Mapped[int] = mapped_column(
        ForeignKey("bus_trips.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stop_id: Mapped[int] = mapped_column(
        ForeignKey("bus_stops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stop_sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    arrival_time: Mapped[str | None] = mapped_column(String(8), nullable=True)
    departure_time: Mapped[str | None] = mapped_column(String(8), nullable=True)
    pickup_type: Mapped[str | None] = mapped_column(String(24), nullable=True)
    drop_off_type: Mapped[str | None] = mapped_column(String(24), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    trip: Mapped["Trip"] = relationship(back_populates="stop_times")
    stop: Mapped["BusStop"] = relationship()


class RealtimeObservation(Base):
    """Authorised realtime observation. Never synthesised for UI presentation."""

    __tablename__ = "realtime_observations"
    __table_args__ = (
        Index("ix_realtime_entity_observed", "entity_type", "entity_id", "observed_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    entity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    entity_id: Mapped[int] = mapped_column(Integer, nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    delay_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source: Mapped[str] = mapped_column(String(160), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_authorized: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="0"
    )
    raw_payload: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class RailwayStation(Base):
    __tablename__ = "railway_stations"
    __table_args__ = (
        Index("ix_railway_stations_name", "name"),
        Index("uq_railway_stations_code", "code", unique=True),
        Index("uq_railway_stations_source_external", "data_source_id", "external_id", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    facility_id: Mapped[int | None] = mapped_column(
        ForeignKey("facilities.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    city: Mapped[str] = mapped_column(String(120), nullable=False, default="", server_default="")
    address: Mapped[str | None] = mapped_column(String(300), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    data_source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True, index=True
    )
    external_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="unverified", server_default="unverified"
    )
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    facility: Mapped["Facility | None"] = relationship(foreign_keys=[facility_id])
    data_source: Mapped["DataSource | None"] = relationship(foreign_keys=[data_source_id])
    train_stops: Mapped[list["TrainStop"]] = relationship(back_populates="station")


class Train(Base):
    __tablename__ = "trains"
    __table_args__ = (
        Index("ix_trains_number", "train_number"),
        Index("uq_trains_source_external", "data_source_id", "external_id", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    operator_id: Mapped[int | None] = mapped_column(
        ForeignKey("transport_operators.id", ondelete="SET NULL"), nullable=True, index=True
    )
    train_number: Mapped[str] = mapped_column(String(20), nullable=False)
    train_name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    data_source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True, index=True
    )
    external_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="1"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    operator: Mapped["TransportOperator | None"] = relationship(back_populates="trains")
    data_source: Mapped["DataSource | None"] = relationship(foreign_keys=[data_source_id])
    stops: Mapped[list["TrainStop"]] = relationship(
        back_populates="train",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="TrainStop.stop_sequence",
    )
    delays: Mapped[list["TrainDelayRecord"]] = relationship(
        back_populates="train", cascade="all, delete-orphan", passive_deletes=True
    )


class TrainStop(Base):
    __tablename__ = "train_stops"
    __table_args__ = (
        Index("uq_train_stops_sequence", "train_id", "stop_sequence", unique=True),
        Index("ix_train_stops_station", "station_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    train_id: Mapped[int] = mapped_column(
        ForeignKey("trains.id", ondelete="CASCADE"), nullable=False, index=True
    )
    station_id: Mapped[int] = mapped_column(
        ForeignKey("railway_stations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stop_sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    arrival_time: Mapped[str | None] = mapped_column(String(8), nullable=True)
    departure_time: Mapped[str | None] = mapped_column(String(8), nullable=True)
    day_offset: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    platform: Mapped[str | None] = mapped_column(String(20), nullable=True)
    distance_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    train: Mapped["Train"] = relationship(back_populates="stops")
    station: Mapped["RailwayStation"] = relationship(back_populates="train_stops")


class TrainDelayRecord(Base):
    __tablename__ = "train_delay_records"
    __table_args__ = (
        Index("ix_train_delays_train_recorded", "train_id", "recorded_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    train_id: Mapped[int] = mapped_column(
        ForeignKey("trains.id", ondelete="CASCADE"), nullable=False, index=True
    )
    station_id: Mapped[int | None] = mapped_column(
        ForeignKey("railway_stations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    recorded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    delay_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status_note: Mapped[str | None] = mapped_column(String(300), nullable=True)
    source: Mapped[str] = mapped_column(String(160), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    train: Mapped["Train"] = relationship(back_populates="delays")
