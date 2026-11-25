"""Administrator data-source registry and OpenStreetMap import endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.database.session import get_db
from app.models import User
from app.schemas.data_source import (
    DataSourceCreate,
    DataSourceDeleteResponse,
    DataSourceRead,
    DataSourceUpdate,
)
from app.schemas.facility_image import FacilityImageRead, FacilityImageReview
from app.schemas.imports import ImportHistoryResponse
from app.schemas.osm import (
    OsmImportPreview,
    OsmImportRequest,
    OsmImportResult,
    OsmTileJobCreate,
    OsmTileJobRead,
    OsmTileRetryRequest,
    OsmTileRunRequest,
)
from app.services import (
    data_source_service,
    facility_image_service,
    import_history_service,
    osm_import_service,
    osm_tile_import_service,
)
from app.services.audit_service import client_ip

router = APIRouter(
    prefix="/admin", tags=["Administrator"], dependencies=[Depends(require_admin)]
)


@router.get("/data-sources", response_model=list[DataSourceRead])
def list_data_sources(db: Session = Depends(get_db)) -> list[DataSourceRead]:
    return [DataSourceRead(**item) for item in data_source_service.list_sources(db)]


@router.post(
    "/data-sources",
    response_model=DataSourceRead,
    status_code=status.HTTP_201_CREATED,
)
def create_data_source(
    payload: DataSourceCreate,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> DataSourceRead:
    try:
        result = data_source_service.create_source(
            db,
            payload.model_dump(),
            actor=admin,
            ip_address=client_ip(request),
        )
    except data_source_service.DataSourceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return DataSourceRead(**result)


@router.put("/data-sources/{source_id}", response_model=DataSourceRead)
def update_data_source(
    source_id: int,
    payload: DataSourceUpdate,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> DataSourceRead:
    values = payload.model_dump(exclude_unset=True)
    try:
        result = data_source_service.update_source(
            db,
            source_id,
            values,
            actor=admin,
            ip_address=client_ip(request),
        )
    except data_source_service.DataSourceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return DataSourceRead(**result)


@router.delete("/data-sources/{source_id}", response_model=DataSourceDeleteResponse)
def delete_data_source(
    source_id: int,
    request: Request,
    detach_facilities: bool = False,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> DataSourceDeleteResponse:
    try:
        result = data_source_service.delete_source(
            db,
            source_id,
            actor=admin,
            detach_facilities=detach_facilities,
            ip_address=client_ip(request),
        )
    except data_source_service.DataSourceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return DataSourceDeleteResponse(**result)


@router.post(
    "/data-sources/{source_id}/osm/preview",
    response_model=OsmImportPreview,
)
def preview_osm_import(
    source_id: int,
    payload: OsmImportRequest,
    db: Session = Depends(get_db),
) -> OsmImportPreview:
    try:
        source = data_source_service.get_source(db, source_id)
        result = osm_import_service.preview_osm(db, source, payload)
    except data_source_service.DataSourceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    except osm_import_service.OsmImportError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return OsmImportPreview(**result)


@router.post(
    "/data-sources/{source_id}/osm/import",
    response_model=OsmImportResult,
    status_code=status.HTTP_201_CREATED,
)
def commit_osm_import(
    source_id: int,
    payload: OsmImportRequest,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> OsmImportResult:
    try:
        source = data_source_service.get_source(db, source_id)
        result = osm_import_service.commit_osm(
            db,
            source,
            payload,
            actor=admin,
            ip_address=client_ip(request),
        )
    except data_source_service.DataSourceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    except osm_import_service.OsmImportError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return OsmImportResult(**result)


@router.post(
    "/osm/tile-jobs",
    response_model=OsmTileJobRead,
    status_code=status.HTTP_201_CREATED,
)
def create_osm_tile_job(
    payload: OsmTileJobCreate,
    db: Session = Depends(get_db),
) -> OsmTileJobRead:
    try:
        source = data_source_service.get_source(db, payload.source_id)
        job = osm_tile_import_service.create_job(
            source,
            OsmImportRequest(
                bbox=payload.bbox,
                include=payload.include,
                city=payload.city,
                district=payload.district,
                state=payload.state,
            ),
            tile_degrees=payload.tile_degrees,
            max_attempts=payload.max_attempts,
        )
    except data_source_service.DataSourceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    except osm_tile_import_service.OsmTileError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return OsmTileJobRead(**osm_tile_import_service.job_read(job))


@router.get("/osm/tile-jobs", response_model=list[OsmTileJobRead])
def list_osm_tile_jobs() -> list[OsmTileJobRead]:
    return [
        OsmTileJobRead(**osm_tile_import_service.job_read(job))
        for job in osm_tile_import_service.list_jobs()
    ]


@router.get("/osm/tile-jobs/{job_id}", response_model=OsmTileJobRead)
def get_osm_tile_job(job_id: str) -> OsmTileJobRead:
    try:
        job = osm_tile_import_service.load_job(job_id)
    except osm_tile_import_service.OsmTileError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return OsmTileJobRead(**osm_tile_import_service.job_read(job))


@router.post("/osm/tile-jobs/{job_id}/run", response_model=OsmTileJobRead)
def run_osm_tile_job(
    job_id: str,
    payload: OsmTileRunRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> OsmTileJobRead:
    try:
        job = osm_tile_import_service.load_job(job_id)
        source = data_source_service.get_source(db, job["source_id"])
        result = osm_tile_import_service.run_job(
            db,
            source,
            job_id,
            actor=admin,
            max_tiles=payload.max_tiles,
            budget_seconds=payload.budget_seconds,
            fetch=osm_import_service.fetch_osm_map if payload.use_map_api else None,
        )
    except data_source_service.DataSourceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    except osm_tile_import_service.OsmTileError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return OsmTileJobRead(**result)


@router.post("/osm/tile-jobs/{job_id}/retry", response_model=OsmTileJobRead)
def retry_osm_tile_job(
    job_id: str,
    payload: OsmTileRetryRequest,
) -> OsmTileJobRead:
    try:
        result = osm_tile_import_service.retry_failed(
            job_id, indices=payload.indices
        )
    except osm_tile_import_service.OsmTileError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return OsmTileJobRead(**result)


@router.get("/import-runs", response_model=ImportHistoryResponse)
def list_import_runs(
    limit: int = Query(default=50, ge=1, le=200),
    source_id: int | None = Query(default=None, ge=1),
    status_filter: str | None = Query(
        default=None, alias="status", pattern="^(succeeded|partial|failed)$"
    ),
    db: Session = Depends(get_db),
) -> ImportHistoryResponse:
    return ImportHistoryResponse(
        summary=import_history_service.summary(db),
        items=[
            item
            for item in import_history_service.list_runs(
                db, limit=limit, source_id=source_id, status_filter=status_filter
            )
        ],
    )


@router.get("/images/review", response_model=list[FacilityImageRead])
def list_image_review_queue(
    status_filter: str = Query(
        default="pending", alias="status", pattern="^(pending|approved|rejected|all)$"
    ),
    db: Session = Depends(get_db),
) -> list[FacilityImageRead]:
    return [
        FacilityImageRead(**item)
        for item in facility_image_service.list_review_queue(
            db, status_filter=None if status_filter == "all" else status_filter
        )
    ]


@router.post("/images/{image_id}/review", response_model=FacilityImageRead)
def review_facility_image(
    image_id: int,
    payload: FacilityImageReview,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> FacilityImageRead:
    try:
        result = facility_image_service.review_image(
            db,
            image_id,
            admin=admin,
            decision=payload.decision,
            verified_facility_match=payload.verified_facility_match,
            note=payload.note,
        )
    except facility_image_service.FacilityImageError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return FacilityImageRead(**result)


@router.get("/photos/missing-count")
def missing_photo_count(db: Session = Depends(get_db)) -> dict:
    count = facility_image_service.missing_photo_facility_count(db)
    return {
        "facilities_without_photo": count,
        "message": (
            "Counted from stored photo records only. A neutral placeholder is shown "
            "where no licensed photo has been verified for the exact facility."
        ),
    }
