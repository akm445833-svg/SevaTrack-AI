"""Administrator-only monitoring, import and verification endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.config import settings
from app.core.constants import DATA_ORIGINS, VERIFICATION_STATUSES
from app.database.session import get_db
from app.models import Facility, FacilityVerificationEvent, User
from app.schemas.dashboard import RiskItem
from app.schemas.facility import FacilityListItem, FacilityListResponse
from app.schemas.imports import FacilityImportPreview, FacilityImportResult
from app.schemas.verification import (
    VerificationEventRead,
    VerificationRequest,
    VerificationResult,
)
from app.services import (
    dashboard_service,
    facility_image_service,
    facility_service,
    import_service,
    notification_service,
)
from app.services.prediction_service import refresh_predictions
from app.services.storage import StorageError, get_storage
from app.utils.dates import utcnow

router = APIRouter(
    prefix="/admin", tags=["Administrator"], dependencies=[Depends(require_admin)]
)


@router.get("/operations-summary")
def operations_summary(db: Session = Depends(get_db)) -> dict:
    return dashboard_service.build_operations_summary(db)


@router.get("/risks", response_model=list[RiskItem])
def high_risk_facilities(
    limit: int = Query(default=50, ge=1, le=200),
    risk: str | None = Query(default=None, pattern="^(Low|Moderate|High|Critical)$"),
    db: Session = Depends(get_db),
) -> list[RiskItem]:
    return [RiskItem(**item) for item in dashboard_service.build_risk_list(db, limit=limit, risk=risk)]


@router.post("/predictions/refresh")
def refresh_all_predictions(db: Session = Depends(get_db)) -> dict:
    created = refresh_predictions(db)
    return {
        "updated": created,
        "message": f"Generated {created} new prediction snapshots",
    }


@router.post("/facilities/import/preview", response_model=FacilityImportPreview)
async def preview_facility_import(
    file: UploadFile = File(...),
    data_origin: str = Form(default="other"),
    source_name: str | None = Form(default=None),
    source_url: str | None = Form(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> FacilityImportPreview:
    content = await file.read()
    preview = import_service.preview_facilities(
        db,
        filename=file.filename or "upload",
        content=content,
        data_origin=data_origin,
        source_name=source_name,
        source_url=source_url,
    )
    return FacilityImportPreview(**preview)


@router.post("/facilities/import", response_model=FacilityImportResult)
async def commit_facility_import(
    file: UploadFile = File(...),
    data_origin: str = Form(default="other"),
    source_name: str | None = Form(default=None),
    source_url: str | None = Form(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> FacilityImportResult:
    content = await file.read()
    result = import_service.commit_facilities(
        db,
        filename=file.filename or "upload",
        content=content,
        data_origin=data_origin,
        source_name=source_name,
        source_url=source_url,
    )
    return FacilityImportResult(**result)


@router.get("/facilities/review", response_model=FacilityListResponse)
def review_queue(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    verification_status: str | None = Query(
        default="unverified",
        pattern="^(unverified|verified|rejected)$",
    ),
    data_origin: str | None = Query(
        default=None,
        pattern="^(official|admin|citizen_report|synthetic_demo|open_data|authorized_feed|other)$",
    ),
    search: str | None = Query(default=None, max_length=120),
    state: str | None = Query(default=None, max_length=80),
    facility_type: str | None = Query(default=None, max_length=80),
    sort: str = Query(default="name", pattern="^(name|state|reliability|risk|availability)$"),
    db: Session = Depends(get_db),
) -> FacilityListResponse:
    # Synthetic demonstration facilities can never be verified, so they are kept
    # out of the review queue entirely.
    items, total, pages = facility_service.list_facilities(
        db,
        page=page,
        page_size=page_size,
        search=search,
        state=state,
        facility_type=facility_type,
        verification_status=verification_status,
        data_origin=data_origin,
        exclude_synthetic=True,
        sort=sort,
    )
    return FacilityListResponse(
        items=[FacilityListItem(**item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


def _event_payload(event: FacilityVerificationEvent, admin_name: str | None) -> dict:
    return {
        "id": event.id,
        "facility_id": event.facility_id,
        "admin_id": event.admin_id,
        "admin_name": admin_name,
        "action": event.action,
        "previous_status": event.previous_status,
        "note": event.note,
        "created_at": event.created_at,
    }


@router.post(
    "/facilities/{facility_id}/verification",
    response_model=VerificationResult,
    status_code=status.HTTP_201_CREATED,
)
def decide_facility_verification(
    facility_id: int,
    payload: VerificationRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> VerificationResult:
    facility = db.get(Facility, facility_id)
    if facility is None:
        raise HTTPException(status_code=404, detail=f"Facility {facility_id} was not found")

    if facility.data_origin == "synthetic_demo":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Synthetic demonstration facilities cannot be verified or rejected. "
                "They remain permanently labelled as synthetic demo data."
            ),
        )

    previous_status = facility.verification_status
    now = utcnow()
    if payload.action == "verify":
        facility.verification_status = "verified"
        facility.verified_by = admin.id
        facility.verified_at = now
        facility.last_verified_at = now
        action = "verified"
    else:
        facility.verification_status = "rejected"
        facility.verified_by = None
        facility.verified_at = None
        facility.last_verified_at = now
        action = "rejected"

    event = FacilityVerificationEvent(
        facility_id=facility.id,
        admin_id=admin.id,
        action=action,
        previous_status=previous_status,
        note=payload.note,
        created_at=now,
    )
    db.add(event)
    db.commit()
    db.refresh(facility)
    db.refresh(event)

    if previous_status != facility.verification_status:
        notification_service.notify_facility_watchers(
            db,
            facility.id,
            category="facility",
            event="facility_verification_changed",
            title=f"Verification updated: {facility.facility_name}",
            message=(
                f"{admin.name} changed the verification status of "
                f"{facility.facility_name} from '{previous_status}' to "
                f"'{facility.verification_status}'."
                + (f" Note: {payload.note}" if payload.note else "")
            ),
            link=f"/facilities/{facility.id}",
            payload={
                "facility_id": facility.id,
                "previous_status": previous_status,
                "verification_status": facility.verification_status,
            },
            exclude_user_id=admin.id,
        )

    return VerificationResult(
        facility_id=facility.id,
        facility_name=facility.facility_name,
        verification_status=facility.verification_status,
        data_origin=facility.data_origin,
        verified_by=facility.verified_by,
        verifier_name=admin.name,
        verified_at=facility.verified_at,
        last_verified_at=facility.last_verified_at,
        event=VerificationEventRead(**_event_payload(event, admin.name)),
    )


@router.get(
    "/facilities/{facility_id}/verification-history",
    response_model=list[VerificationEventRead],
)
def facility_verification_history(
    facility_id: int,
    db: Session = Depends(get_db),
) -> list[VerificationEventRead]:
    if db.get(Facility, facility_id) is None:
        raise HTTPException(status_code=404, detail=f"Facility {facility_id} was not found")
    events = (
        db.query(FacilityVerificationEvent, User.name)
        .outerjoin(User, User.id == FacilityVerificationEvent.admin_id)
        .filter(FacilityVerificationEvent.facility_id == facility_id)
        .order_by(
            FacilityVerificationEvent.created_at.desc(),
            FacilityVerificationEvent.id.desc(),
        )
        .all()
    )
    return [
        VerificationEventRead(**_event_payload(event, admin_name))
        for event, admin_name in events
    ]


@router.get("/provenance/options")
def provenance_options() -> dict:
    return {
        "data_origins": DATA_ORIGINS,
        "verification_statuses": VERIFICATION_STATUSES,
    }


@router.get("/storage/orphans")
def storage_orphans(
    grace_hours: int = Query(default=settings.orphan_grace_hours, ge=0, le=24 * 365),
    db: Session = Depends(get_db),
) -> dict:
    """Report stored files without a database row (read-only, no deletion)."""
    try:
        orphans = facility_image_service.orphan_candidates(db, grace_hours)
        missing = facility_image_service.missing_database_files(db)
    except StorageError as exc:
        raise HTTPException(status_code=503, detail=exc.detail) from None
    return {
        "backend": settings.storage_backend,
        "grace_hours": grace_hours,
        "orphan_count": len(orphans),
        "orphans": orphans,
        "missing_file_count": len(missing),
        "missing_files": missing,
    }


@router.post("/storage/cleanup")
def cleanup_storage(
    dry_run: bool = Query(default=True),
    grace_hours: int = Query(default=settings.orphan_grace_hours, ge=0, le=24 * 365),
    db: Session = Depends(get_db),
) -> dict:
    """Delete orphaned uploads past the grace period. Dry-run unless explicit."""
    try:
        orphans = facility_image_service.orphan_candidates(db, grace_hours)
    except StorageError as exc:
        raise HTTPException(status_code=503, detail=exc.detail) from None

    deleted: list[dict] = []
    failed: list[dict] = []
    if not dry_run:
        for item in orphans:
            try:
                if get_storage(item["scope"]).delete(item["key"]):
                    deleted.append(item)
                else:
                    failed.append({**item, "error": "delete returned false"})
            except StorageError as exc:
                failed.append({**item, "error": exc.detail})

    return {
        "dry_run": dry_run,
        "grace_hours": grace_hours,
        "orphan_count": len(orphans),
        "orphans": orphans,
        "deleted_count": len(deleted),
        "deleted": deleted,
        "failed_count": len(failed),
        "failed": failed,
    }
