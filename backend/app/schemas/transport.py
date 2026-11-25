"""Transport API schemas for published schedules and live-feed states."""
from __future__ import annotations

from datetime import datetime
from urllib.parse import urlparse

from pydantic import BaseModel, Field, field_validator


class LiveStatus(BaseModel):
    available: bool
    message: str
    source: str | None = None
    last_observed_at: datetime | None = None


class TransportMeta(BaseModel):
    modes: list[str]
    schedule_disclaimer: str
    live: LiveStatus
    railway_live: LiveStatus
    bus_routes: int
    bus_stops: int
    metro_stations: int
    trains: int
    railway_stations: int
    data_sources: list[str] = Field(default_factory=list)


class BusStopRead(BaseModel):
    id: int
    facility_id: int | None = None
    name: str
    code: str | None = None
    latitude: float
    longitude: float
    city: str = ""
    mode: str = "bus"
    description: str | None = None
    source_url: str | None = None
    data_source_id: int | None = None
    data_source_name: str | None = None
    external_id: str | None = None
    verification_status: str
    last_synced_at: datetime | None = None
    distance_km: float | None = None


class RouteStopRead(BaseModel):
    stop_id: int
    stop_name: str
    stop_code: str | None = None
    latitude: float
    longitude: float
    direction: str
    stop_sequence: int
    distance_km: float | None = None


class ServiceCalendarRead(BaseModel):
    id: int
    service_id: str
    monday: bool
    tuesday: bool
    wednesday: bool
    thursday: bool
    friday: bool
    saturday: bool
    sunday: bool
    start_date: str | None = None
    end_date: str | None = None


class StopTimeRead(BaseModel):
    stop_id: int
    stop_name: str
    stop_sequence: int
    arrival_time: str | None = None
    departure_time: str | None = None
    pickup_type: str | None = None
    drop_off_type: str | None = None


class TripRead(BaseModel):
    id: int
    external_id: str
    headsign: str | None = None
    direction: str
    stop_times: list[StopTimeRead] = Field(default_factory=list)


class BusRouteRead(BaseModel):
    id: int
    short_name: str
    long_name: str | None = None
    description: str | None = None
    city: str = ""
    route_type: str
    color: str | None = None
    operator_name: str | None = None
    source_url: str | None = None
    data_source_id: int | None = None
    data_source_name: str | None = None
    external_id: str | None = None
    is_active: bool
    last_synced_at: datetime | None = None
    stops: list[RouteStopRead] = Field(default_factory=list)
    calendars: list[ServiceCalendarRead] = Field(default_factory=list)
    trips: list[TripRead] = Field(default_factory=list)
    schedule_note: str


class BusRouteListResponse(BaseModel):
    items: list[BusRouteRead]
    total: int
    page: int
    page_size: int
    pages: int


class UpcomingDeparture(BaseModel):
    route_id: int
    route_short_name: str
    headsign: str | None = None
    scheduled_time: str
    day_name: str
    source_url: str | None = None
    note: str


class BusStopDetail(BaseModel):
    stop: BusStopRead
    routes: list[BusRouteRead] = Field(default_factory=list)
    upcoming_departures: list[UpcomingDeparture] = Field(default_factory=list)
    schedule_note: str


class RailwayStationRead(BaseModel):
    id: int
    facility_id: int | None = None
    name: str
    code: str | None = None
    latitude: float
    longitude: float
    city: str = ""
    address: str | None = None
    source_url: str | None = None
    data_source_id: int | None = None
    data_source_name: str | None = None
    external_id: str | None = None
    verification_status: str = "unverified"
    last_synced_at: datetime | None = None
    distance_km: float | None = None


class TrainStopRead(BaseModel):
    station_id: int
    station_name: str
    station_code: str | None = None
    stop_sequence: int
    arrival_time: str | None = None
    departure_time: str | None = None
    day_offset: int
    platform: str | None = None
    distance_km: float | None = None


class TrainDelayRead(BaseModel):
    id: int
    station_id: int | None = None
    station_name: str | None = None
    recorded_at: datetime
    delay_minutes: int
    status_note: str | None = None
    source: str
    source_url: str | None = None


class TrainRead(BaseModel):
    id: int
    train_number: str
    train_name: str
    description: str | None = None
    operator_name: str | None = None
    source_url: str | None = None
    data_source_id: int | None = None
    data_source_name: str | None = None
    is_active: bool
    stops: list[TrainStopRead] = Field(default_factory=list)
    delays: list[TrainDelayRead] = Field(default_factory=list)
    live: LiveStatus
    schedule_note: str


class TrainListResponse(BaseModel):
    items: list[TrainRead]
    total: int
    page: int
    page_size: int
    pages: int


class GTFSImportRow(BaseModel):
    row_number: int
    status: str
    errors: list[str] = Field(default_factory=list)
    external_id: str | None = None
    name: str | None = None


class GTFSImportPreview(BaseModel):
    filename: str
    summary: dict
    rows: list[GTFSImportRow]
    files: list[str] = Field(default_factory=list)


class GTFSImportResult(BaseModel):
    filename: str
    summary: dict
    created_routes: int = 0
    created_stops: int = 0
    created_trips: int = 0
    created_stop_times: int = 0
    issues: list[GTFSImportRow] = Field(default_factory=list)


class RailwayImportPreview(BaseModel):
    filename: str
    summary: dict
    rows: list[GTFSImportRow]


class RailwayImportResult(BaseModel):
    filename: str
    summary: dict
    created_trains: int = 0
    created_stations: int = 0
    created_stops: int = 0
    issues: list[GTFSImportRow] = Field(default_factory=list)


class RealtimeObservationCreate(BaseModel):
    entity_type: str = Field(pattern="^(bus_vehicle|bus_trip|train)$")
    entity_id: int = Field(ge=1)
    observed_at: datetime
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    delay_seconds: int | None = Field(default=None, ge=-86400, le=86400)
    source: str = Field(min_length=2, max_length=160)
    source_url: str | None = Field(default=None, max_length=500)
    raw_payload: str | None = Field(default=None, max_length=20000)

    @field_validator("source_url")
    @classmethod
    def _validate_source_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        parsed = urlparse(cleaned)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("source_url must be a valid http(s) URL")
        return cleaned


class RealtimeObservationRead(BaseModel):
    id: int
    entity_type: str
    entity_id: int
    observed_at: datetime
    latitude: float | None = None
    longitude: float | None = None
    delay_seconds: int | None = None
    source: str
    is_authorized: bool
    created_at: datetime
