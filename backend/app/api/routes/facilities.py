"""Facility CRUD, filtering, history and operational record intake."""
from __future__ import annotations

from datetime import datetime

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.api.file_responses import inline_file_response
from app.database.session import get_db
from app.models import Facility, OperationalRecord, User
from app.schemas.facility import (
    FacilityCreate,
    FacilityDeleteResponse,
    FacilityDetail,
    FacilityListItem,
    FacilityListResponse,
    FacilityRead,
    FacilityUpdate,
    NearbyFacility,
)
from app.schemas.facility_image import FacilityImageRead
from app.schemas.records import (
    OperationalRecordCreate,
    OperationalRecordCreateResponse,
    OperationalRecordRead,
)
from app.services import facility_image_service, facility_service
from app.services.prediction_service import PredictionError, build_snapshot

router = APIRouter(prefix="/facilities", tags=["Facilities"])


@router.get("", response_model=FacilityListResponse)
def list_facilities(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=120),
    state: str | None = Query(default=None, max_length=80),
    district: str | None = Query(default=None, max_length=120),
    facility_type: str | None = Query(default=None, max_length=80),
    verification_status: str | None = Query(
        default=None, pattern="^(unverified|verified|rejected)$"
    ),
    data_origin: str | None = Query(
        default=None, pattern="^(official|admin|citizen_report|synthetic_demo|other)$"
    ),
    sort: str = Query(default="name", pattern="^(name|state|reliability|risk|availability)$"),
    db: Session = Depends(get_db),
) -> FacilityListResponse:
    items, total, pages = facility_service.list_facilities(
        db,
        page=page,
        page_size=page_size,
        search=search,
        state=state,
        district=district,
        facility_type=facility_type,
        verification_status=verification_status,
        data_origin=data_origin,
        sort=sort,
    )
    return FacilityListResponse(
        items=[FacilityListItem(**item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


@router.get("/meta/filters")
def facility_filters(db: Session = Depends(get_db)) -> dict:
    return facility_service.facility_meta(db)


@router.get("/nearby", response_model=list[NearbyFacility])
def nearby_facilities(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    radius_km: float = Query(25, gt=0, le=500),
    limit: int = Query(20, ge=1, le=100),
    facility_type: str | None = Query(default=None, max_length=80),
    availability: str | None = Query(
        default=None, pattern="^(available|unavailable|unknown)$"
    ),
    search: str | None = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
) -> list[NearbyFacility]:
    items = facility_service.nearby_facilities(
        db,
        latitude=latitude,
        longitude=longitude,
        radius_km=radius_km,
        limit=limit,
        facility_type=facility_type,
        availability=availability,
        search=search,
    )
    return [NearbyFacility(**item) for item in items]


@router.get("/{facility_id}", response_model=FacilityDetail)
def get_facility(facility_id: int, db: Session = Depends(get_db)) -> FacilityDetail:
    detail = facility_service.get_facility_detail(db, facility_id)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"Facility {facility_id} was not found")
    return FacilityDetail(**detail)


@router.get("/{facility_id}/images", response_model=list[FacilityImageRead])
def list_facility_images(facility_id: int, db: Session = Depends(get_db)) -> list[FacilityImageRead]:
    return [
        FacilityImageRead(**item)
        for item in facility_image_service.list_images(db, facility_id)
    ]


@router.post(
    "/{facility_id}/images",
    response_model=FacilityImageRead,
    status_code=status.HTTP_201_CREATED,
)
async def upload_facility_image(
    facility_id: int,
    file: UploadFile = File(...),
    caption: str | None = Form(default=None),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> FacilityImageRead:
    content = await file.read()
    item = facility_image_service.create_image(
        db,
        facility_id,
        admin=admin,
        filename=file.filename,
        content_type=file.content_type,
        data=content,
        caption=caption,
    )
    return FacilityImageRead(**item)


@router.get("/{facility_id}/images/{image_id}/content")
def get_facility_image_content(
    facility_id: int,
    image_id: int,
    db: Session = Depends(get_db),
) -> Response:
    image = facility_image_service.get_image(db, facility_id, image_id)
    return inline_file_response(
        facility_image_service.read_image_bytes(image),
        image.content_type,
        image.original_filename,
    )


@router.delete(
    "/{facility_id}/images/{image_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_facility_image(
    facility_id: int,
    image_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> Response:
    facility_image_service.delete_image(db, facility_id, image_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{facility_id}/history")
def get_facility_history(
    facility_id: int,
    days: int = Query(default=120, ge=30, le=365),
    db: Session = Depends(get_db),
) -> dict:
    history = facility_service.facility_history(db, facility_id, days=days)
    if history is None:
        raise HTTPException(status_code=404, detail=f"Facility {facility_id} was not found")
    return history


@router.post("", response_model=FacilityRead, status_code=status.HTTP_201_CREATED)
def create_facility(
    payload: FacilityCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> FacilityRead:
    values = payload.model_dump()
    values["source_name"] = values.get("source_name") or "Administrator entry"
    facility = Facility(
        **values,
        data_origin="admin",
        verification_status="unverified",
    )
    db.add(facility)
    db.commit()
    db.refresh(facility)
    return FacilityRead.model_validate(facility)


@router.put("/{facility_id}", response_model=FacilityDetail)
def update_facility(
    facility_id: int,
    payload: FacilityUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> FacilityDetail:
    facility = db.get(Facility, facility_id)
    if facility is None:
        raise HTTPException(status_code=404, detail=f"Facility {facility_id} was not found")
    for field, value in payload.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(facility, field, value)
    db.commit()
    detail = facility_service.get_facility_detail(db, facility_id)
    return FacilityDetail(**detail)


@router.delete("/{facility_id}", response_model=FacilityDeleteResponse)
def delete_facility(
    facility_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> FacilityDeleteResponse:
    facility = db.get(Facility, facility_id)
    if facility is None:
        raise HTTPException(status_code=404, detail=f"Facility {facility_id} was not found")
    name = facility.facility_name
    db.delete(facility)
    db.commit()
    return FacilityDeleteResponse(
        message=f"Facility '{name}' and its related records were deleted", facility_id=facility_id
    )


@router.post(
    "/{facility_id}/records",
    response_model=OperationalRecordCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_operational_record(
    facility_id: int,
    payload: OperationalRecordCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> OperationalRecordCreateResponse:
    facility = db.get(Facility, facility_id)
    if facility is None:
        raise HTTPException(status_code=404, detail=f"Facility {facility_id} was not found")

    exists = (
        db.query(OperationalRecord)
        .filter(
            OperationalRecord.facility_id == facility_id,
            OperationalRecord.recorded_at
            == datetime.combine(payload.recorded_at, datetime.min.time()),
        )
        .first()
    )
    if exists is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"An operational record for {payload.recorded_at.isoformat()} already exists",
        )

    record = OperationalRecord(
        facility_id=facility_id,
        recorded_at=datetime.combine(payload.recorded_at, datetime.min.time()),
        operational_status=payload.operational_status,
        uptime_hours=payload.uptime_hours,
        downtime_hours=payload.downtime_hours,
        utilization_rate=payload.utilization_rate,
        data_source=payload.data_source,
        is_synthetic=False,
    )
    db.add(record)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"An operational record for {payload.recorded_at.isoformat()} already exists",
        ) from None
    db.refresh(record)

    refreshed = False
    try:
        build_snapshot(db, facility, persist=True)
        refreshed = True
    except PredictionError:
        refreshed = False

    return OperationalRecordCreateResponse(
        record=OperationalRecordRead.model_validate(record),
        prediction_refreshed=refreshed,
        message=(
            "Operational record stored and predictions refreshed"
            if refreshed
            else "Operational record stored; prediction was not refreshed (need >= 7 days of history)"
        ),
    )


@router.get("/{facility_id}/records", response_model=list[OperationalRecordRead])
def list_operational_records(
    facility_id: int,
    limit: int = Query(default=60, ge=1, le=365),
    db: Session = Depends(get_db),
) -> list[OperationalRecordRead]:
    if db.get(Facility, facility_id) is None:
        raise HTTPException(status_code=404, detail=f"Facility {facility_id} was not found")
    records = (
        db.query(OperationalRecord)
        .filter(OperationalRecord.facility_id == facility_id)
        .order_by(OperationalRecord.recorded_at.desc())
        .limit(limit)
        .all()
    )
    return [OperationalRecordRead.model_validate(record) for record in records]
