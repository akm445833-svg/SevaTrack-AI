"""Administrator transport imports and authorised live-feed ingestion."""
from __future__ import annotations

from datetime import timezone

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.api.uploads import read_upload_limited
from app.core.config import settings
from app.database.session import get_db
from app.models import DataSource, User
from app.schemas.transport import (
    GTFSImportPreview,
    GTFSImportResult,
    RailwayImportPreview,
    RailwayImportResult,
    RealtimeObservationCreate,
    RealtimeObservationRead,
)
from app.services import data_source_service, transport_service
from app.services.audit_service import client_ip
from app.utils.dates import utcnow

router = APIRouter(
    prefix="/admin/transport",
    tags=["Administrator"],
    dependencies=[Depends(require_admin)],
)


def _source(db: Session, source_id: int) -> DataSource:
    try:
        return data_source_service.get_source(db, source_id)
    except data_source_service.DataSourceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None


@router.post(
    "/data-sources/{source_id}/gtfs/preview",
    response_model=GTFSImportPreview,
)
async def preview_gtfs(
    source_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> GTFSImportPreview:
    _source(db, source_id)
    content = await read_upload_limited(
        file, max_bytes=transport_service.MAX_GTFS_BYTES
    )
    try:
        result = transport_service.preview_gtfs(
            db, filename=file.filename or "gtfs.zip", content=content
        )
    except transport_service.TransportError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return GTFSImportPreview(**result)


@router.post(
    "/data-sources/{source_id}/gtfs/import",
    response_model=GTFSImportResult,
    status_code=status.HTTP_201_CREATED,
)
async def commit_gtfs(
    source_id: int,
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> GTFSImportResult:
    source = _source(db, source_id)
    content = await read_upload_limited(
        file, max_bytes=transport_service.MAX_GTFS_BYTES
    )
    try:
        result = transport_service.commit_gtfs(
            db,
            source=source,
            filename=file.filename or "gtfs.zip",
            content=content,
            actor=admin,
            ip_address=client_ip(request),
        )
    except transport_service.TransportError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return GTFSImportResult(**result)


@router.post(
    "/data-sources/{source_id}/railway/preview",
    response_model=RailwayImportPreview,
)
async def preview_railway(
    source_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> RailwayImportPreview:
    _source(db, source_id)
    content = await read_upload_limited(
        file, max_bytes=transport_service.MAX_CSV_BYTES
    )
    try:
        result = transport_service.preview_railway(
            db, filename=file.filename or "railway.csv", content=content
        )
    except transport_service.TransportError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return RailwayImportPreview(**result)


@router.post(
    "/data-sources/{source_id}/railway/import",
    response_model=RailwayImportResult,
    status_code=status.HTTP_201_CREATED,
)
async def commit_railway(
    source_id: int,
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> RailwayImportResult:
    source = _source(db, source_id)
    content = await read_upload_limited(
        file, max_bytes=transport_service.MAX_CSV_BYTES
    )
    try:
        result = transport_service.commit_railway_csv(
            db,
            source=source,
            filename=file.filename or "railway.csv",
            content=content,
            actor=admin,
            ip_address=client_ip(request),
        )
    except transport_service.TransportError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return RailwayImportResult(**result)


@router.post(
    "/live/observations",
    response_model=RealtimeObservationRead,
    status_code=status.HTTP_201_CREATED,
)
def ingest_live_observation(
    payload: RealtimeObservationCreate,
    db: Session = Depends(get_db),
) -> RealtimeObservationRead:
    """Accept an observation only when an authorised feed is configured.

    This is an adapter, not a simulator: with no feed URL and credential the
    endpoint refuses and the API keeps reporting live tracking as unavailable.
    """
    if not (settings.gtfs_realtime_url and settings.gtfs_realtime_api_key):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=transport_service.live_status(db)["message"],
        )
    observed_at = payload.observed_at
    if observed_at.tzinfo is not None:
        observed_at = observed_at.astimezone(timezone.utc).replace(tzinfo=None)
    if observed_at > utcnow():
        raise HTTPException(
            status_code=422, detail="observed_at cannot be in the future"
        )
    observation = transport_service.record_live_observation(
        db,
        entity_type=payload.entity_type,
        entity_id=payload.entity_id,
        observed_at=observed_at,
        latitude=payload.latitude,
        longitude=payload.longitude,
        delay_seconds=payload.delay_seconds,
        source=payload.source,
        source_url=payload.source_url,
        raw_payload=payload.raw_payload,
        is_authorized=True,
    )
    db.commit()
    db.refresh(observation)
    return RealtimeObservationRead(
        id=observation.id,
        entity_type=observation.entity_type,
        entity_id=observation.entity_id,
        observed_at=observation.observed_at,
        latitude=observation.latitude,
        longitude=observation.longitude,
        delay_seconds=observation.delay_seconds,
        source=observation.source,
        is_authorized=observation.is_authorized,
        created_at=observation.created_at,
    )
