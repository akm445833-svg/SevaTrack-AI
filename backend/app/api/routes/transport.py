"""Public transport endpoints: published schedules, stops and trains."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.transport import (
    BusRouteListResponse,
    BusRouteRead,
    BusStopDetail,
    BusStopRead,
    RailwayStationRead,
    TrainListResponse,
    TrainRead,
    TransportMeta,
)
from app.services import transport_service

router = APIRouter(prefix="/transport", tags=["Transport"])


@router.get("/meta", response_model=TransportMeta)
def transport_meta(db: Session = Depends(get_db)) -> TransportMeta:
    return TransportMeta(**transport_service.transport_meta(db))


@router.get("/routes", response_model=BusRouteListResponse)
def list_routes(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=120),
    route_type: str | None = Query(default=None, max_length=24),
    operator: str | None = Query(default=None, max_length=160),
    active_only: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> BusRouteListResponse:
    items, total, pages = transport_service.list_routes(
        db,
        page=page,
        page_size=page_size,
        search=search,
        route_type=route_type,
        operator=operator,
        active_only=active_only,
    )
    return BusRouteListResponse(
        items=[BusRouteRead(**item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


@router.get("/routes/{route_id}", response_model=BusRouteRead)
def get_route(route_id: int, db: Session = Depends(get_db)) -> BusRouteRead:
    try:
        return BusRouteRead(**transport_service.get_route(db, route_id))
    except transport_service.TransportError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None


@router.get("/stops", response_model=list[BusStopRead])
def list_stops(
    search: str | None = Query(default=None, max_length=120),
    mode: str | None = Query(default=None, pattern="^(bus|metro)$", max_length=16),
    latitude: float | None = Query(default=None, ge=-90, le=90),
    longitude: float | None = Query(default=None, ge=-180, le=180),
    radius_km: float | None = Query(default=None, gt=0, le=500),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[BusStopRead]:
    if (latitude is None) != (longitude is None):
        raise HTTPException(
            status_code=422, detail="latitude and longitude must be provided together"
        )
    return [
        BusStopRead(**item)
        for item in transport_service.list_stops(
            db,
            search=search,
            mode=mode,
            latitude=latitude,
            longitude=longitude,
            radius_km=radius_km,
            limit=limit,
        )
    ]


@router.get("/stops/{stop_id}", response_model=BusStopDetail)
def get_stop(
    stop_id: int,
    at: datetime | None = Query(default=None),
    db: Session = Depends(get_db),
) -> BusStopDetail:
    try:
        return BusStopDetail(**transport_service.get_stop(db, stop_id, at=at))
    except transport_service.TransportError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None


@router.get("/stations", response_model=list[RailwayStationRead])
def list_stations(
    search: str | None = Query(default=None, max_length=120),
    latitude: float | None = Query(default=None, ge=-90, le=90),
    longitude: float | None = Query(default=None, ge=-180, le=180),
    radius_km: float | None = Query(default=None, gt=0, le=500),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[RailwayStationRead]:
    if (latitude is None) != (longitude is None):
        raise HTTPException(
            status_code=422, detail="latitude and longitude must be provided together"
        )
    return [
        RailwayStationRead(**item)
        for item in transport_service.list_stations(
            db,
            search=search,
            latitude=latitude,
            longitude=longitude,
            radius_km=radius_km,
            limit=limit,
        )
    ]


@router.get("/trains", response_model=TrainListResponse)
def list_trains(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=120),
    station_id: int | None = Query(default=None, ge=1),
    active_only: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> TrainListResponse:
    items, total, pages = transport_service.list_trains(
        db,
        page=page,
        page_size=page_size,
        search=search,
        station_id=station_id,
        active_only=active_only,
    )
    return TrainListResponse(
        items=[TrainRead(**item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


@router.get("/trains/{train_id}", response_model=TrainRead)
def get_train(train_id: int, db: Session = Depends(get_db)) -> TrainRead:
    try:
        return TrainRead(**transport_service.get_train(db, train_id))
    except transport_service.TransportError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
