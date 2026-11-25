"""Transport intelligence: published schedules and authorised live feeds.

Every timetable row here comes from an imported GTFS archive or a railway CSV
supplied by an administrator. Nothing is synthesised: when no live feed is
configured, ``live_status`` returns an explicit unavailable state and the API
continues to serve published schedules only.
"""
from __future__ import annotations

import csv
import io
import zipfile
from datetime import date, datetime, timedelta
from urllib.parse import urlparse

from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.constants import (
    LIVE_FEED_UNAVAILABLE,
    RAILWAY_LIVE_UNAVAILABLE,
    SCHEDULE_DISCLAIMER,
    TRANSPORT_MODES,
)


from app.models import (
    BusRoute,
    BusStop,
    DataSource,
    RailwayStation,
    RealtimeObservation,
    RouteStop,
    ServiceCalendar,
    StopTime,
    Train,
    TrainDelayRecord,
    TrainStop,
    TransportOperator,
    Trip,
    User,
)
from app.services import audit_service, import_history_service
from app.services.geo_service import haversine_km
from app.utils.dates import utcnow


def _safe_url(value: str | None) -> str | None:
    """Return only http(s) URLs so stored feed links cannot execute script."""
    if not value:
        return None
    parsed = urlparse(value.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    return value.strip()


DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
DAY_FIELDS = [
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
]
MAX_GTFS_BYTES = 25 * 1024 * 1024
MAX_GTFS_ROWS = 50_000
MAX_CSV_BYTES = 5 * 1024 * 1024
MAX_CSV_ROWS = 20_000


class TransportError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


# --------------------------------------------------------------------------- #
# Live-feed adapters
# --------------------------------------------------------------------------- #
def live_status(db: Session | None = None) -> dict:
    """Report whether an authorised realtime feed is actually configured."""
    url = (settings.gtfs_realtime_url or "").strip()
    key = (settings.gtfs_realtime_api_key or "").strip()
    if not url or not key:
        return {"available": False, "message": LIVE_FEED_UNAVAILABLE, "source": None}
    last = None
    if db is not None:
        last = (
            db.query(RealtimeObservation)
            .filter(RealtimeObservation.is_authorized.is_(True))
            .order_by(RealtimeObservation.observed_at.desc())
            .first()
        )
    stale = None
    if last is not None:
        age = utcnow() - last.observed_at
        if age > timedelta(minutes=settings.transport_live_max_age_minutes):
            stale = last.observed_at
    if stale is not None:
        return {
            "available": False,
            "message": (
                "The authorised live feed has no recent observations. "
                "Showing published schedules."
            ),
            "source": last.source if last else None,
            "last_observed_at": stale,
        }
    return {
        "available": True,
        "message": "Authorised live feed configured. Observations appear only when received.",
        "source": url,
        "last_observed_at": last.observed_at if last else None,
    }


def railway_live_status() -> dict:
    url = (settings.railway_live_api_url or "").strip()
    key = (settings.railway_live_api_key or "").strip()
    if not url or not key:
        return {"available": False, "message": RAILWAY_LIVE_UNAVAILABLE, "source": None}
    return {
        "available": True,
        "message": (
            "Authorised railway feed configured. Running status is shown only for "
            "observations actually received."
        ),
        "source": url,
    }


def transport_meta(db: Session) -> dict:
    sources = [
        name
        for (name,) in db.query(DataSource.name)
        .filter(DataSource.source_type.in_(["gtfs", "open_government", "authorized_api"]))
        .order_by(DataSource.name.asc())
        .all()
    ]
    return {
        "modes": TRANSPORT_MODES,
        "schedule_disclaimer": SCHEDULE_DISCLAIMER,
        "live": live_status(db),
        "railway_live": railway_live_status(),
        "bus_routes": int(
            db.query(func.count(BusRoute.id)).filter(BusRoute.route_type == "bus").scalar() or 0
        ),
        "bus_stops": int(
            db.query(func.count(BusStop.id)).filter(BusStop.mode == "bus").scalar() or 0
        ),
        "metro_stations": int(
            db.query(func.count(BusStop.id)).filter(BusStop.mode == "metro").scalar() or 0
        ),
        "trains": int(db.query(func.count(Train.id)).scalar() or 0),
        "railway_stations": int(db.query(func.count(RailwayStation.id)).scalar() or 0),
        "data_sources": sources,
    }


# --------------------------------------------------------------------------- #
# Payload helpers
# --------------------------------------------------------------------------- #
def _stop_payload(
    stop: BusStop, source_name: str | None, distance_km: float | None = None
) -> dict:
    return {
        "id": stop.id,
        "facility_id": stop.facility_id,
        "name": stop.name,
        "code": stop.code,
        "latitude": stop.latitude,
        "longitude": stop.longitude,
        "city": stop.city,
        "mode": stop.mode,
        "description": stop.description,
        "source_url": _safe_url(stop.source_url),
        "data_source_id": stop.data_source_id,
        "data_source_name": source_name,
        "external_id": stop.external_id,
        "verification_status": stop.verification_status,
        "last_synced_at": stop.last_synced_at,
        "distance_km": distance_km,
    }


def _route_stop_payload(route_stop: RouteStop, stop: BusStop) -> dict:
    return {
        "stop_id": stop.id,
        "stop_name": stop.name,
        "stop_code": stop.code,
        "latitude": stop.latitude,
        "longitude": stop.longitude,
        "direction": route_stop.direction,
        "stop_sequence": route_stop.stop_sequence,
        "distance_km": route_stop.distance_km,
    }


def _calendar_payload(calendar: ServiceCalendar) -> dict:
    return {
        "id": calendar.id,
        "service_id": calendar.service_id,
        "monday": bool(calendar.monday),
        "tuesday": bool(calendar.tuesday),
        "wednesday": bool(calendar.wednesday),
        "thursday": bool(calendar.thursday),
        "friday": bool(calendar.friday),
        "saturday": bool(calendar.saturday),
        "sunday": bool(calendar.sunday),
        "start_date": calendar.start_date.isoformat() if calendar.start_date else None,
        "end_date": calendar.end_date.isoformat() if calendar.end_date else None,
    }


def _stop_time_payload(stop_time: StopTime, stop: BusStop) -> dict:
    return {
        "stop_id": stop.id,
        "stop_name": stop.name,
        "stop_sequence": stop_time.stop_sequence,
        "arrival_time": stop_time.arrival_time,
        "departure_time": stop_time.departure_time,
        "pickup_type": stop_time.pickup_type,
        "drop_off_type": stop_time.drop_off_type,
    }


def _trip_payload(trip: Trip, stop_times: list[dict]) -> dict:
    return {
        "id": trip.id,
        "external_id": trip.external_id,
        "headsign": trip.headsign,
        "direction": trip.direction,
        "stop_times": stop_times,
    }


def list_routes(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
    route_type: str | None = None,
    operator: str | None = None,
    active_only: bool = True,
    limit: int | None = None,
) -> tuple[list[dict], int, int]:
    query = (
        db.query(BusRoute, TransportOperator.name, DataSource.name)
        .outerjoin(TransportOperator, TransportOperator.id == BusRoute.operator_id)
        .outerjoin(DataSource, DataSource.id == BusRoute.data_source_id)
    )
    if search:
        like = f"%{search.strip()}%"
        query = query.filter(
            or_(
                BusRoute.short_name.ilike(like),
                BusRoute.long_name.ilike(like),
                BusRoute.description.ilike(like),
            )
        )
    if route_type:
        query = query.filter(BusRoute.route_type == route_type)
    if operator:
        query = query.filter(TransportOperator.name == operator)
    if active_only:
        query = query.filter(BusRoute.is_active.is_(True))
    query = query.order_by(BusRoute.short_name.asc(), BusRoute.id.asc())
    total = query.count()
    if limit is not None:
        rows = query.limit(limit).all()
    else:
        rows = query.offset((page - 1) * page_size).limit(page_size).all()
    ids = [route.id for route, _, _ in rows]
    stops = _route_stops(db, ids)
    calendars = _calendars(db, ids)
    items = [
        _route_payload(
            route,
            operator_name,
            source_name,
            stops.get(route.id, []),
            calendars.get(route.id, []),
            [],
        )
        for route, operator_name, source_name in rows
    ]
    pages = max(1, (total + page_size - 1) // page_size)
    return items, total, pages


def _route_stops(db: Session, route_ids: list[int]) -> dict[int, list[dict]]:
    if not route_ids:
        return {}
    rows = (
        db.query(RouteStop, BusStop)
        .join(BusStop, BusStop.id == RouteStop.stop_id)
        .filter(RouteStop.route_id.in_(route_ids))
        .order_by(RouteStop.route_id.asc(), RouteStop.direction.asc(), RouteStop.stop_sequence.asc())
        .all()
    )
    grouped: dict[int, list[dict]] = {route_id: [] for route_id in route_ids}
    for route_stop, stop in rows:
        grouped.setdefault(route_stop.route_id, []).append(_route_stop_payload(route_stop, stop))
    return grouped


def _calendars(db: Session, route_ids: list[int]) -> dict[int, list[dict]]:
    if not route_ids:
        return {}
    rows = (
        db.query(ServiceCalendar)
        .filter(ServiceCalendar.route_id.in_(route_ids))
        .order_by(ServiceCalendar.service_id.asc())
        .all()
    )
    grouped: dict[int, list[dict]] = {route_id: [] for route_id in route_ids}
    for calendar in rows:
        grouped.setdefault(calendar.route_id, []).append(_calendar_payload(calendar))
    return grouped


def _route_payload(
    route: BusRoute,
    operator_name: str | None,
    source_name: str | None,
    stops: list[dict],
    calendars: list[dict],
    trips: list[dict],
) -> dict:
    return {
        "id": route.id,
        "short_name": route.short_name,
        "long_name": route.long_name,
        "description": route.description,
        "city": route.city,
        "route_type": route.route_type,
        "color": route.color,
        "operator_name": operator_name,
        "source_url": _safe_url(route.source_url),
        "data_source_id": route.data_source_id,
        "data_source_name": source_name,
        "external_id": route.external_id,
        "is_active": bool(route.is_active),
        "last_synced_at": route.last_synced_at,
        "stops": stops,
        "calendars": calendars,
        "trips": trips,
        "schedule_note": SCHEDULE_DISCLAIMER,
    }


def get_route(db: Session, route_id: int, *, include_trips: bool = True) -> dict:
    row = (
        db.query(BusRoute, TransportOperator.name, DataSource.name)
        .outerjoin(TransportOperator, TransportOperator.id == BusRoute.operator_id)
        .outerjoin(DataSource, DataSource.id == BusRoute.data_source_id)
        .filter(BusRoute.id == route_id)
        .first()
    )
    if row is None:
        raise TransportError(404, f"Bus route {route_id} was not found")
    route, operator_name, source_name = row
    trips: list[dict] = []
    if include_trips:
        trip_rows = (
            db.query(Trip)
            .filter(Trip.route_id == route_id)
            .order_by(Trip.external_id.asc())
            .limit(200)
            .all()
        )
        trip_ids = [trip.id for trip in trip_rows]
        payloads = _trip_stop_times(db, trip_ids)
        trips = [_trip_payload(trip, payloads.get(trip.id, [])) for trip in trip_rows]
    return _route_payload(
        route,
        operator_name,
        source_name,
        _route_stops(db, [route_id]).get(route_id, []),
        _calendars(db, [route_id]).get(route_id, []),
        trips,
    )


def _trip_stop_times(db: Session, trip_ids: list[int]) -> dict[int, list[dict]]:
    if not trip_ids:
        return {}
    rows = (
        db.query(StopTime, BusStop)
        .join(BusStop, BusStop.id == StopTime.stop_id)
        .filter(StopTime.trip_id.in_(trip_ids))
        .order_by(StopTime.trip_id.asc(), StopTime.stop_sequence.asc())
        .all()
    )
    grouped: dict[int, list[dict]] = {trip_id: [] for trip_id in trip_ids}
    for stop_time, stop in rows:
        grouped.setdefault(stop_time.trip_id, []).append(_stop_time_payload(stop_time, stop))
    return grouped


def list_stops(
    db: Session,
    *,
    search: str | None = None,
    mode: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    radius_km: float | None = None,
    limit: int = 50,
) -> list[dict]:
    query = db.query(BusStop, DataSource.name).outerjoin(
        DataSource, DataSource.id == BusStop.data_source_id
    )
    if mode:
        query = query.filter(BusStop.mode == mode)
    if search:
        like = f"%{search.strip()}%"
        query = query.filter(or_(BusStop.name.ilike(like), BusStop.code.ilike(like)))
    rows = query.order_by(BusStop.name.asc(), BusStop.id.asc()).limit(max(limit * 4, limit)).all()
    if latitude is not None and longitude is not None:
        decorated = [
            (
                stop,
                source_name,
                haversine_km(latitude, longitude, stop.latitude, stop.longitude),
            )
            for stop, source_name in rows
        ]
        if radius_km is not None:
            decorated = [item for item in decorated if item[2] <= radius_km]
        decorated.sort(key=lambda item: item[2])
        decorated = decorated[:limit]
        return [_stop_payload(stop, source_name, round(distance, 2)) for stop, source_name, distance in decorated]
    return [_stop_payload(stop, source_name) for stop, source_name in rows[:limit]]


def get_stop(
    db: Session, stop_id: int, *, at: datetime | None = None
) -> dict:
    row = (
        db.query(BusStop, DataSource.name)
        .outerjoin(DataSource, DataSource.id == BusStop.data_source_id)
        .filter(BusStop.id == stop_id)
        .first()
    )
    if row is None:
        raise TransportError(404, f"Bus stop {stop_id} was not found")
    stop, source_name = row
    route_ids = [
        route_id
        for (route_id,) in db.query(RouteStop.route_id)
        .filter(RouteStop.stop_id == stop_id)
        .distinct()
        .all()
    ]
    routes: list[dict] = []
    if route_ids:
        route_rows = (
            db.query(BusRoute, TransportOperator.name, DataSource.name)
            .outerjoin(TransportOperator, TransportOperator.id == BusRoute.operator_id)
            .outerjoin(DataSource, DataSource.id == BusRoute.data_source_id)
            .filter(BusRoute.id.in_(route_ids))
            .order_by(BusRoute.short_name.asc())
            .all()
        )
        route_stops = _route_stops(db, route_ids)
        route_calendars = _calendars(db, route_ids)
        routes = [
            _route_payload(
                route,
                operator_name,
                route_source,
                route_stops.get(route.id, []),
                route_calendars.get(route.id, []),
                [],
            )
            for route, operator_name, route_source in route_rows
        ]
    return {
        "stop": _stop_payload(stop, source_name),
        "routes": routes,
        "upcoming_departures": _upcoming_departures(db, stop_id, at or utcnow()),
        "schedule_note": SCHEDULE_DISCLAIMER,
    }


def _time_to_seconds(value: str | None) -> int | None:
    if not value:
        return None
    parts = value.split(":")
    if len(parts) < 2:
        return None
    try:
        hours = int(parts[0])
        minutes = int(parts[1])
        seconds = int(parts[2]) if len(parts) > 2 else 0
    except ValueError:
        return None
    if hours < 0 or minutes < 0 or seconds < 0:
        return None
    return hours * 3600 + minutes * 60 + seconds


def _upcoming_departures(db: Session, stop_id: int, at: datetime) -> list[dict]:
    weekday = at.weekday()
    day_field = DAY_FIELDS[weekday]
    now_seconds = at.hour * 3600 + at.minute * 60 + at.second
    rows = (
        db.query(StopTime, Trip, BusRoute, ServiceCalendar)
        .join(Trip, Trip.id == StopTime.trip_id)
        .join(BusRoute, BusRoute.id == Trip.route_id)
        .outerjoin(ServiceCalendar, ServiceCalendar.id == Trip.calendar_id)
        .filter(StopTime.stop_id == stop_id)
        .filter(BusRoute.is_active.is_(True))
        .all()
    )
    today = at.date()
    departures: list[dict] = []
    for stop_time, trip, route, calendar in rows:
        if calendar is None:
            continue
        if not getattr(calendar, day_field, False):
            continue
        if calendar.start_date and today < calendar.start_date:
            continue
        if calendar.end_date and today > calendar.end_date:
            continue
        seconds = _time_to_seconds(stop_time.departure_time or stop_time.arrival_time)
        if seconds is None:
            continue
        # GTFS times beyond 24:00 belong to the next service day.
        if seconds >= 24 * 3600:
            seconds -= 24 * 3600
        if seconds < now_seconds:
            continue
        departures.append(
            {
                "route_id": route.id,
                "route_short_name": route.short_name,
                "headsign": trip.headsign,
                "scheduled_time": (stop_time.departure_time or stop_time.arrival_time or "")[:5],
                "day_name": DAY_NAMES[weekday],
                "source_url": _safe_url(route.source_url),
                "note": "Published timetable time, not live tracking",
                "_sort": seconds,
            }
        )
    departures.sort(key=lambda item: item["_sort"])
    for item in departures:
        item.pop("_sort", None)
    return departures[:10]


def list_stations(
    db: Session,
    *,
    search: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    radius_km: float | None = None,
    limit: int = 50,
) -> list[dict]:
    query = db.query(RailwayStation, DataSource.name).outerjoin(
        DataSource, DataSource.id == RailwayStation.data_source_id
    )
    if search:
        like = f"%{search.strip()}%"
        query = query.filter(
            or_(RailwayStation.name.ilike(like), RailwayStation.code.ilike(like))
        )
    rows = query.order_by(RailwayStation.name.asc()).limit(max(limit * 4, limit)).all()
    decorated = [
        (
            station,
            source_name,
            haversine_km(latitude, longitude, station.latitude, station.longitude)
            if latitude is not None and longitude is not None
            else None,
        )
        for station, source_name in rows
    ]
    if radius_km is not None and latitude is not None and longitude is not None:
        decorated = [item for item in decorated if item[2] is not None and item[2] <= radius_km]
    if latitude is not None and longitude is not None:
        decorated.sort(key=lambda item: item[2] if item[2] is not None else 1e9)
    decorated = decorated[:limit]
    return [
        {
            "id": station.id,
            "facility_id": station.facility_id,
            "name": station.name,
            "code": station.code,
            "latitude": station.latitude,
            "longitude": station.longitude,
            "city": station.city,
            "address": station.address,
            "source_url": _safe_url(station.source_url),
            "data_source_id": station.data_source_id,
            "data_source_name": source_name,
            "external_id": station.external_id,
            "verification_status": station.verification_status,
            "last_synced_at": station.last_synced_at,
            "distance_km": round(distance, 2) if distance is not None else None,
        }
        for station, source_name, distance in decorated
    ]


def _train_payload(
    train: Train,
    operator_name: str | None,
    source_name: str | None,
    stops: list[dict],
    delays: list[dict],
) -> dict:
    return {
        "id": train.id,
        "train_number": train.train_number,
        "train_name": train.train_name,
        "description": train.description,
        "operator_name": operator_name,
        "source_url": _safe_url(train.source_url),
        "data_source_id": train.data_source_id,
        "data_source_name": source_name,
        "is_active": bool(train.is_active),
        "stops": stops,
        "delays": delays,
        "live": railway_live_status(),
        "schedule_note": SCHEDULE_DISCLAIMER,
    }


def _train_stop_payload(stop: TrainStop, station: RailwayStation) -> dict:
    return {
        "station_id": station.id,
        "station_name": station.name,
        "station_code": station.code,
        "stop_sequence": stop.stop_sequence,
        "arrival_time": stop.arrival_time,
        "departure_time": stop.departure_time,
        "day_offset": stop.day_offset,
        "platform": stop.platform,
        "distance_km": stop.distance_km,
    }


def _train_stops(db: Session, train_ids: list[int]) -> dict[int, list[dict]]:
    if not train_ids:
        return {}
    rows = (
        db.query(TrainStop, RailwayStation)
        .join(RailwayStation, RailwayStation.id == TrainStop.station_id)
        .filter(TrainStop.train_id.in_(train_ids))
        .order_by(TrainStop.train_id.asc(), TrainStop.stop_sequence.asc())
        .all()
    )
    grouped: dict[int, list[dict]] = {train_id: [] for train_id in train_ids}
    for stop, station in rows:
        grouped.setdefault(stop.train_id, []).append(_train_stop_payload(stop, station))
    return grouped


def _train_delays(db: Session, train_ids: list[int]) -> dict[int, list[dict]]:
    if not train_ids:
        return {}
    rows = (
        db.query(TrainDelayRecord, RailwayStation.name)
        .outerjoin(RailwayStation, RailwayStation.id == TrainDelayRecord.station_id)
        .filter(TrainDelayRecord.train_id.in_(train_ids))
        .order_by(TrainDelayRecord.recorded_at.desc())
        .all()
    )
    grouped: dict[int, list[dict]] = {train_id: [] for train_id in train_ids}
    for delay, station_name in rows:
        grouped.setdefault(delay.train_id, []).append(
            {
                "id": delay.id,
                "station_id": delay.station_id,
                "station_name": station_name,
                "recorded_at": delay.recorded_at,
                "delay_minutes": delay.delay_minutes,
                "status_note": delay.status_note,
                "source": delay.source,
                "source_url": _safe_url(delay.source_url),
            }
        )
    return grouped


def list_trains(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
    station_id: int | None = None,
    active_only: bool = True,
    limit: int | None = None,
) -> tuple[list[dict], int, int]:
    query = (
        db.query(Train, TransportOperator.name, DataSource.name)
        .outerjoin(TransportOperator, TransportOperator.id == Train.operator_id)
        .outerjoin(DataSource, DataSource.id == Train.data_source_id)
    )
    if search:
        like = f"%{search.strip()}%"
        query = query.filter(
            or_(Train.train_number.ilike(like), Train.train_name.ilike(like))
        )
    if station_id is not None:
        query = query.join(TrainStop, TrainStop.train_id == Train.id).filter(
            TrainStop.station_id == station_id
        )
    if active_only:
        query = query.filter(Train.is_active.is_(True))
    query = query.order_by(Train.train_number.asc(), Train.id.asc())
    total = query.count()
    if limit is not None:
        rows = query.limit(limit).all()
    else:
        rows = query.offset((page - 1) * page_size).limit(page_size).all()
    ids = [train.id for train, _, _ in rows]
    stops = _train_stops(db, ids)
    delays = _train_delays(db, ids)
    items = [
        _train_payload(
            train,
            operator_name,
            source_name,
            stops.get(train.id, []),
            delays.get(train.id, []),
        )
        for train, operator_name, source_name in rows
    ]
    pages = max(1, (total + page_size - 1) // page_size)
    return items, total, pages


def get_train(db: Session, train_id: int) -> dict:
    row = (
        db.query(Train, TransportOperator.name, DataSource.name)
        .outerjoin(TransportOperator, TransportOperator.id == Train.operator_id)
        .outerjoin(DataSource, DataSource.id == Train.data_source_id)
        .filter(Train.id == train_id)
        .first()
    )
    if row is None:
        raise TransportError(404, f"Train {train_id} was not found")
    train, operator_name, source_name = row
    return _train_payload(
        train,
        operator_name,
        source_name,
        _train_stops(db, [train.id]).get(train.id, []),
        _train_delays(db, [train.id]).get(train.id, []),
    )


# --------------------------------------------------------------------------- #
# GTFS static import
# --------------------------------------------------------------------------- #
def _decode(raw: bytes) -> str:
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise TransportError(422, "GTFS text files must be UTF-8 encoded") from None


def _read_table(archive: zipfile.ZipFile, name: str) -> tuple[list[str], list[dict]]:
    try:
        raw = archive.read(name)
    except KeyError:
        raise TransportError(422, f"GTFS archive is missing {name}") from None
    if len(raw) > MAX_GTFS_BYTES:
        raise TransportError(422, f"{name} is larger than the 25 MB import limit")
    reader = csv.DictReader(io.StringIO(_decode(raw)))
    headers = [header.strip() for header in (reader.fieldnames or [])]
    rows: list[dict] = []
    for index, raw_row in enumerate(reader, start=2):
        if len(rows) >= MAX_GTFS_ROWS:
            raise TransportError(422, f"{name} has more than {MAX_GTFS_ROWS} rows")
        rows.append(
            {
                str(key).strip(): (value or "").strip()
                for key, value in raw_row.items()
                if key is not None
            }
        )
    return headers, rows


def _require(headers: list[str], name: str, columns: list[str]) -> None:
    missing = [column for column in columns if column not in headers]
    if missing:
        raise TransportError(
            422, f"{name} is missing required columns: {', '.join(missing)}"
        )


def _gtfs_tables(content: bytes) -> dict:
    if len(content) > MAX_GTFS_BYTES:
        raise TransportError(422, "GTFS archives must be 25 MB or smaller")
    try:
        archive = zipfile.ZipFile(io.BytesIO(content))
    except zipfile.BadZipFile:
        raise TransportError(422, "Upload a GTFS .zip archive") from None
    with archive:
        names = set(archive.namelist())
        required = {"routes.txt", "stops.txt", "trips.txt", "stop_times.txt"}
        missing = sorted(required - names)
        if missing:
            raise TransportError(
                422, f"GTFS archive is missing: {', '.join(missing)}"
            )
        routes_headers, routes_rows = _read_table(archive, "routes.txt")
        _require(routes_headers, "routes.txt", ["route_id", "route_short_name"])
        stops_headers, stops_rows = _read_table(archive, "stops.txt")
        _require(stops_headers, "stops.txt", ["stop_id", "stop_name", "stop_lat", "stop_lon"])
        trips_headers, trips_rows = _read_table(archive, "trips.txt")
        _require(trips_headers, "trips.txt", ["route_id", "service_id", "trip_id"])
        times_headers, times_rows = _read_table(archive, "stop_times.txt")
        _require(
            times_headers,
            "stop_times.txt",
            ["trip_id", "stop_id", "stop_sequence"],
        )
        calendar_rows: list[dict] = []
        calendar_headers: list[str] = []
        if "calendar.txt" in names:
            calendar_headers, calendar_rows = _read_table(archive, "calendar.txt")
            _require(
                calendar_headers,
                "calendar.txt",
                ["service_id", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"],
            )
        agency_name = None
        if "agency.txt" in names:
            agency_headers, agency_rows = _read_table(archive, "agency.txt")
            if agency_rows and "agency_name" in agency_headers:
                agency_name = agency_rows[0].get("agency_name") or None
    return {
        "files": sorted(names),
        "routes": routes_rows,
        "stops": stops_rows,
        "trips": trips_rows,
        "stop_times": times_rows,
        "calendar": calendar_rows,
        "agency_name": agency_name,
    }


def _gtfs_validation(tables: dict) -> list[dict]:
    issues: list[dict] = []
    stop_ids = {row.get("stop_id") for row in tables["stops"]}
    route_ids = {row.get("route_id") for row in tables["routes"]}
    trip_ids = {row.get("trip_id") for row in tables["trips"]}
    service_ids = {row.get("service_id") for row in tables["calendar"]}
    for index, row in enumerate(tables["routes"], start=2):
        errors = []
        if not row.get("route_short_name"):
            errors.append("route_short_name is required")
        if not row.get("route_id"):
            errors.append("route_id is required")
        if errors:
            issues.append(
                {
                    "row_number": index,
                    "status": "error",
                    "errors": errors,
                    "external_id": row.get("route_id"),
                    "name": row.get("route_short_name"),
                }
            )
    for index, row in enumerate(tables["stops"], start=2):
        errors = []
        try:
            float(row.get("stop_lat", ""))
            float(row.get("stop_lon", ""))
        except ValueError:
            errors.append("stop_lat/stop_lon must be numeric")
        if errors:
            issues.append(
                {
                    "row_number": index,
                    "status": "error",
                    "errors": errors,
                    "external_id": row.get("stop_id"),
                    "name": row.get("stop_name"),
                }
            )
    for index, row in enumerate(tables["trips"], start=2):
        errors = []
        if row.get("route_id") not in route_ids:
            errors.append("trip references an unknown route_id")
        if service_ids and row.get("service_id") not in service_ids:
            errors.append("trip references an unknown service_id")
        if errors:
            issues.append(
                {
                    "row_number": index,
                    "status": "error",
                    "errors": errors,
                    "external_id": row.get("trip_id"),
                    "name": row.get("trip_headsign"),
                }
            )
    for index, row in enumerate(tables["stop_times"], start=2):
        errors = []
        if row.get("trip_id") not in trip_ids:
            errors.append("stop_time references an unknown trip_id")
        if row.get("stop_id") not in stop_ids:
            errors.append("stop_time references an unknown stop_id")
        try:
            int(row.get("stop_sequence", ""))
        except ValueError:
            errors.append("stop_sequence must be an integer")
        if errors:
            issues.append(
                {
                    "row_number": index,
                    "status": "error",
                    "errors": errors,
                    "external_id": row.get("trip_id"),
                    "name": row.get("stop_id"),
                }
            )
    return issues


def preview_gtfs(db: Session, *, filename: str, content: bytes) -> dict:
    tables = _gtfs_tables(content)
    issues = _gtfs_validation(tables)
    summary = {
        "routes": len(tables["routes"]),
        "stops": len(tables["stops"]),
        "trips": len(tables["trips"]),
        "stop_times": len(tables["stop_times"]),
        "calendars": len(tables["calendar"]),
        "issues": len(issues),
        "valid": not issues,
    }
    return {
        "filename": filename,
        "summary": summary,
        "rows": issues[:500],
        "files": tables["files"],
    }


def _gtfs_date(value: str | None) -> date | None:
    if not value or len(value) != 8:
        return None
    try:
        return date(int(value[0:4]), int(value[4:6]), int(value[6:8]))
    except ValueError:
        return None


def _days(value: str | None) -> bool:
    return (value or "").strip() in {"1", "true", "True"}


def _operator(db: Session, name: str | None, mode: str, source: DataSource) -> TransportOperator | None:
    if not name:
        return None
    existing = (
        db.query(TransportOperator)
        .filter(TransportOperator.name == name, TransportOperator.mode == mode)
        .first()
    )
    if existing is not None:
        return existing
    operator = TransportOperator(
        name=name[:160],
        mode=mode,
        homepage_url=source.homepage_url,
        data_source_id=source.id,
        created_at=utcnow(),
    )
    db.add(operator)
    db.flush()
    return operator


def commit_gtfs(
    db: Session,
    *,
    source: DataSource,
    filename: str,
    content: bytes,
    actor: User,
    ip_address: str | None = None,
) -> dict:
    tables = _gtfs_tables(content)
    issues = _gtfs_validation(tables)
    blocking = [issue for issue in issues]
    if blocking:
        raise TransportError(
            422,
            "GTFS archive has validation errors; preview the file and fix them before importing",
        )
    if not source.is_authorized:
        raise TransportError(
            403,
            "GTFS imports require a data source marked as authorised with recorded terms",
        )
    operator_name = tables.get("agency_name") or source.provider or source.name
    operator = _operator(db, operator_name, "bus", source)
    now = utcnow()

    existing_route_ext = {
        external
        for (external,) in db.query(BusRoute.external_id)
        .filter(BusRoute.data_source_id == source.id)
        .all()
    }
    existing_stop_ext = {
        external
        for (external,) in db.query(BusStop.external_id)
        .filter(BusStop.data_source_id == source.id)
        .all()
    }
    existing_codes = {
        code for (code,) in db.query(BusStop.code).filter(BusStop.code.isnot(None)).all()
    }

    route_map: dict[str, BusRoute] = {}
    created_routes = 0
    for row in tables["routes"]:
        external = row.get("route_id")
        if not external:
            continue
        if external in existing_route_ext:
            route = (
                db.query(BusRoute)
                .filter(BusRoute.data_source_id == source.id, BusRoute.external_id == external)
                .first()
            )
            if route is not None:
                route_map[external] = route
            continue
        route_type = row.get("route_type") or "3"
        route = BusRoute(
            operator_id=operator.id if operator else None,
            short_name=row.get("route_short_name") or external,
            long_name=row.get("route_long_name") or None,
            description=row.get("route_desc") or None,
            route_type=_gtfs_route_type(route_type),
            color=(row.get("route_color") or "").lstrip("#") or None,
            source_url=source.homepage_url or source.license_url,
            data_source_id=source.id,
            external_id=external,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        db.add(route)
        db.flush()
        route_map[external] = route
        created_routes += 1

    stop_map: dict[str, BusStop] = {}
    created_stops = 0
    for row in tables["stops"]:
        external = row.get("stop_id")
        if not external:
            continue
        if external in existing_stop_ext:
            stop = (
                db.query(BusStop)
                .filter(BusStop.data_source_id == source.id, BusStop.external_id == external)
                .first()
            )
            if stop is not None:
                stop_map[external] = stop
            continue
        code = row.get("stop_code") or None
        if code and code in existing_codes:
            code = None
        stop = BusStop(
            name=row.get("stop_name") or external,
            code=code,
            latitude=float(row["stop_lat"]),
            longitude=float(row["stop_lon"]),
            description=row.get("stop_desc") or None,
            source_url=source.homepage_url or source.license_url,
            data_source_id=source.id,
            external_id=external,
            verification_status="unverified",
            created_at=now,
            updated_at=now,
        )
        db.add(stop)
        db.flush()
        stop_map[external] = stop
        if code:
            existing_codes.add(code)
        created_stops += 1

    calendar_map: dict[tuple[int, str], ServiceCalendar] = {}
    route_ids_by_service: dict[str, set[int]] = {}
    for row in tables["trips"]:
        route = route_map.get(row.get("route_id"))
        service_id = row.get("service_id")
        if route is not None and service_id:
            route_ids_by_service.setdefault(service_id, set()).add(route.id)
    for row in tables["calendar"]:
        external = row.get("service_id")
        if not external:
            continue
        for route_id in route_ids_by_service.get(external, set()):
            existing = (
                db.query(ServiceCalendar)
                .filter(
                    ServiceCalendar.route_id == route_id,
                    ServiceCalendar.service_id == external,
                )
                .first()
            )
            if existing is not None:
                calendar_map[(route_id, external)] = existing
                continue
            calendar = ServiceCalendar(
                route_id=route_id,
                service_id=external[:80],
                monday=_days(row.get("monday")),
                tuesday=_days(row.get("tuesday")),
                wednesday=_days(row.get("wednesday")),
                thursday=_days(row.get("thursday")),
                friday=_days(row.get("friday")),
                saturday=_days(row.get("saturday")),
                sunday=_days(row.get("sunday")),
                start_date=_gtfs_date(row.get("start_date")),
                end_date=_gtfs_date(row.get("end_date")),
                created_at=now,
            )
            db.add(calendar)
            db.flush()
            calendar_map[(route_id, external)] = calendar

    trips_by_external: dict[str, Trip] = {}
    created_trips = 0
    for row in tables["trips"]:
        external = row.get("trip_id")
        route = route_map.get(row.get("route_id"))
        if not external or route is None:
            continue
        existing = (
            db.query(Trip)
            .filter(Trip.route_id == route.id, Trip.external_id == external)
            .first()
        )
        if existing is not None:
            trips_by_external[external] = existing
            continue
        direction = "inbound" if (row.get("direction_id") or "0") == "1" else "outbound"
        calendar = calendar_map.get((route.id, row.get("service_id", "")))
        trip = Trip(
            route_id=route.id,
            calendar_id=calendar.id if calendar else None,
            external_id=external[:120],
            headsign=row.get("trip_headsign") or None,
            direction=direction,
            created_at=now,
        )
        db.add(trip)
        db.flush()
        trips_by_external[external] = trip
        created_trips += 1

    # One RouteStop sequence per route and direction, taken from the earliest trip
    # that serves that direction. This mirrors GTFS shape order without inventing
    # intermediate stops.
    route_direction_seen: set[tuple[int, str]] = set()
    created_stop_times = 0
    for row in tables["stop_times"]:
        trip = trips_by_external.get(row.get("trip_id"))
        stop = stop_map.get(row.get("stop_id"))
        if trip is None or stop is None:
            continue
        try:
            sequence = int(row.get("stop_sequence"))
        except ValueError:
            continue
        key = (trip.route_id, trip.direction)
        if key not in route_direction_seen:
            route_direction_seen.add(key)
            existing = (
                db.query(RouteStop)
                .filter(
                    RouteStop.route_id == trip.route_id,
                    RouteStop.direction == trip.direction,
                    RouteStop.stop_sequence == sequence,
                )
                .first()
            )
            if existing is None:
                db.add(
                    RouteStop(
                        route_id=trip.route_id,
                        stop_id=stop.id,
                        direction=trip.direction,
                        stop_sequence=sequence,
                        distance_km=None,
                        created_at=now,
                    )
                )
        existing_time = (
            db.query(StopTime)
            .filter(
                StopTime.trip_id == trip.id, StopTime.stop_sequence == sequence
            )
            .first()
        )
        if existing_time is None:
            db.add(
                StopTime(
                    trip_id=trip.id,
                    stop_id=stop.id,
                    stop_sequence=sequence,
                    arrival_time=row.get("arrival_time") or None,
                    departure_time=row.get("departure_time") or None,
                    pickup_type=row.get("pickup_type") or None,
                    drop_off_type=row.get("drop_off_type") or None,
                    created_at=now,
                )
            )
            created_stop_times += 1

    summary = {
        "routes": len(tables["routes"]),
        "stops": len(tables["stops"]),
        "trips": len(tables["trips"]),
        "stop_times": len(tables["stop_times"]),
        "calendars": len(tables["calendar"]),
        "issues": 0,
        "valid": True,
    }
    import_history_service.record_run(
        db,
        source_id=source.id,
        kind="gtfs",
        status="succeeded",
        actor=actor,
        filename=filename,
        total=summary["routes"] + summary["stops"] + summary["trips"],
        accepted=created_routes + created_stops + created_trips,
        message=(
            f"{created_routes} routes, {created_stops} stops, {created_trips} trips, "
            f"{created_stop_times} stop times imported"
        ),
    )
    source.last_sync_at = now
    source.last_sync_status = "success"
    source.last_sync_count = created_routes + created_stops + created_trips
    source.last_sync_message = (
        f"{created_routes} routes, {created_stops} stops, {created_trips} trips imported"
    )
    audit_service.record(
        db,
        "gtfs_import_committed",
        actor=actor,
        target_type="data_source",
        target_id=source.id,
        detail=f"Imported GTFS archive {filename}",
        ip_address=ip_address,
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise TransportError(
            409, "The GTFS archive conflicted with existing transport records; nothing was written"
        ) from None
    return {
        "filename": filename,
        "summary": summary,
        "created_routes": created_routes,
        "created_stops": created_stops,
        "created_trips": created_trips,
        "created_stop_times": created_stop_times,
        "issues": [],
    }


def _gtfs_route_type(raw: str) -> str:
    mapping = {
        "0": "tram",
        "1": "metro",
        "2": "rail",
        "3": "bus",
        "4": "ferry",
        "5": "cable_tram",
        "6": "aerial_lift",
        "7": "funicular",
        "11": "trolleybus",
        "12": "monorail",
    }
    return mapping.get(str(raw).strip(), "bus")


# --------------------------------------------------------------------------- #
# Railway CSV import
# --------------------------------------------------------------------------- #
RAILWAY_COLUMNS = {
    "train_number",
    "train_name",
    "station_code",
    "station_name",
    "latitude",
    "longitude",
    "stop_sequence",
}


def _railway_rows(content: bytes) -> list[dict]:
    if len(content) > MAX_CSV_BYTES:
        raise TransportError(422, "Railway CSV files must be 5 MB or smaller")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise TransportError(422, "Railway CSV files must be UTF-8 encoded") from None
    reader = csv.DictReader(io.StringIO(text))
    headers = {header.strip().lower() for header in (reader.fieldnames or [])}
    missing = sorted(RAILWAY_COLUMNS - headers)
    if missing:
        raise TransportError(
            422, f"Railway CSV is missing required columns: {', '.join(missing)}"
        )
    rows: list[dict] = []
    for index, raw in enumerate(reader, start=2):
        if len(rows) >= MAX_CSV_ROWS:
            raise TransportError(422, f"At most {MAX_CSV_ROWS} railway rows per import")
        row = {
            str(key).strip().lower(): (value or "").strip()
            for key, value in raw.items()
            if key is not None
        }
        rows.append(row)
    return rows


def _railway_validation(rows: list[dict]) -> list[dict]:
    issues: list[dict] = []
    seen: set[tuple[str, int]] = set()
    for index, row in enumerate(rows, start=2):
        errors: list[str] = []
        if not row.get("train_number"):
            errors.append("train_number is required")
        if not row.get("train_name"):
            errors.append("train_name is required")
        if not row.get("station_code") and not row.get("station_name"):
            errors.append("station_code or station_name is required")
        try:
            float(row.get("latitude", ""))
            float(row.get("longitude", ""))
        except ValueError:
            errors.append("latitude and longitude must be numeric")
        try:
            sequence = int(row.get("stop_sequence", ""))
        except ValueError:
            errors.append("stop_sequence must be an integer")
            sequence = -1
        key = (row.get("train_number", ""), sequence)
        if sequence >= 0 and key in seen:
            errors.append("duplicate stop_sequence for this train")
        seen.add(key)
        if errors:
            issues.append(
                {
                    "row_number": index,
                    "status": "error",
                    "errors": errors,
                    "external_id": row.get("train_number"),
                    "name": row.get("train_name"),
                }
            )
    return issues


def preview_railway(db: Session, *, filename: str, content: bytes) -> dict:
    rows = _railway_rows(content)
    issues = _railway_validation(rows)
    trains = {row.get("train_number") for row in rows if row.get("train_number")}
    stations = {
        row.get("station_code") or row.get("station_name")
        for row in rows
        if row.get("station_code") or row.get("station_name")
    }
    summary = {
        "rows": len(rows),
        "trains": len(trains),
        "stations": len(stations),
        "issues": len(issues),
        "valid": not issues,
    }
    return {"filename": filename, "summary": summary, "rows": issues[:500]}


def commit_railway_csv(
    db: Session,
    *,
    source: DataSource,
    filename: str,
    content: bytes,
    actor: User,
    ip_address: str | None = None,
) -> dict:
    rows = _railway_rows(content)
    issues = _railway_validation(rows)
    if issues:
        raise TransportError(
            422, "Railway CSV has validation errors; preview the file and fix them first"
        )
    if not source.is_authorized:
        raise TransportError(
            403,
            "Railway imports require a data source marked as authorised with recorded terms",
        )
    now = utcnow()
    operator_name = source.provider or source.name
    operator = _operator(db, operator_name, "train", source)

    created_stations = 0
    created_trains = 0
    created_stops = 0
    station_map: dict[str, RailwayStation] = {}
    train_map: dict[str, Train] = {}
    for row in rows:
        code = row.get("station_code") or None
        name = row.get("station_name") or code or "Unnamed station"
        station = None
        if code:
            station = (
                db.query(RailwayStation)
                .filter(RailwayStation.code == code)
                .first()
            )
        if station is None:
            station = RailwayStation(
                name=name[:200],
                code=code[:40] if code else None,
                latitude=float(row["latitude"]),
                longitude=float(row["longitude"]),
                address=row.get("address") or None,
                source_url=source.homepage_url or source.license_url,
                data_source_id=source.id,
                external_id=code or name,
                created_at=now,
            )
            db.add(station)
            db.flush()
            created_stations += 1
        station_map[code or name] = station

        number = row["train_number"]
        train = train_map.get(number)
        if train is None:
            train = (
                db.query(Train)
                .filter(Train.data_source_id == source.id, Train.external_id == number)
                .first()
            )
        if train is None:
            train = Train(
                operator_id=operator.id if operator else None,
                train_number=number[:20],
                train_name=row["train_name"][:200],
                description=row.get("train_description") or None,
                source_url=source.homepage_url or source.license_url,
                data_source_id=source.id,
                external_id=number[:120],
                is_active=True,
                created_at=now,
                updated_at=now,
            )
            db.add(train)
            db.flush()
            created_trains += 1
        train_map[number] = train

        sequence = int(row["stop_sequence"])
        existing_stop = (
            db.query(TrainStop)
            .filter(TrainStop.train_id == train.id, TrainStop.stop_sequence == sequence)
            .first()
        )
        if existing_stop is not None:
            continue
        day_offset = 0
        try:
            day_offset = int(row.get("day_offset") or 0)
        except ValueError:
            day_offset = 0
        distance = None
        if row.get("distance_km"):
            try:
                distance = float(row["distance_km"])
            except ValueError:
                distance = None
        db.add(
            TrainStop(
                train_id=train.id,
                station_id=station.id,
                stop_sequence=sequence,
                arrival_time=row.get("arrival_time") or None,
                departure_time=row.get("departure_time") or None,
                day_offset=day_offset,
                platform=row.get("platform") or None,
                distance_km=distance,
                source_url=source.homepage_url or source.license_url,
                created_at=now,
            )
        )
        created_stops += 1

    summary = {
        "rows": len(rows),
        "trains": len(train_map),
        "stations": len(station_map),
        "issues": 0,
        "valid": True,
    }
    import_history_service.record_run(
        db,
        source_id=source.id,
        kind="railway_csv",
        status="succeeded",
        actor=actor,
        filename=filename,
        total=len(rows),
        accepted=created_stops,
        message=(
            f"{created_trains} trains, {created_stations} stations, "
            f"{created_stops} stops imported"
        ),
    )
    source.last_sync_at = now
    source.last_sync_status = "success"
    source.last_sync_count = created_trains
    source.last_sync_message = (
        f"{created_trains} trains, {created_stations} stations imported"
    )
    audit_service.record(
        db,
        "railway_import_committed",
        actor=actor,
        target_type="data_source",
        target_id=source.id,
        detail=f"Imported railway CSV {filename}",
        ip_address=ip_address,
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise TransportError(
            409, "The railway CSV conflicted with existing records; nothing was written"
        ) from None
    return {
        "filename": filename,
        "summary": summary,
        "created_trains": created_trains,
        "created_stations": created_stations,
        "created_stops": created_stops,
        "issues": [],
    }


def record_live_observation(
    db: Session,
    *,
    entity_type: str,
    entity_id: int,
    observed_at: datetime,
    latitude: float | None,
    longitude: float | None,
    delay_seconds: int | None,
    source: str,
    source_url: str | None,
    raw_payload: str | None,
    is_authorized: bool,
) -> RealtimeObservation:
    observation = RealtimeObservation(
        entity_type=entity_type[:40],
        entity_id=entity_id,
        observed_at=observed_at,
        latitude=latitude,
        longitude=longitude,
        delay_seconds=delay_seconds,
        source=source[:160],
        source_url=source_url,
        is_authorized=is_authorized,
        raw_payload=raw_payload,
        created_at=utcnow(),
    )
    db.add(observation)
    return observation
