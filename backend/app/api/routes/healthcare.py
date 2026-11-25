"""Public healthcare endpoints: hospitals, doctors and published OPD timetables."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.healthcare import (
    DoctorListResponse,
    DoctorRead,
    HealthcareMeta,
    HospitalListResponse,
    HospitalRead,
    SpecializationRead,
)
from app.services import healthcare_service

router = APIRouter(prefix="/healthcare", tags=["Healthcare"])


@router.get("/meta", response_model=HealthcareMeta)
def healthcare_meta(db: Session = Depends(get_db)) -> HealthcareMeta:
    return HealthcareMeta(**healthcare_service.healthcare_meta(db))


@router.get("/specializations", response_model=list[SpecializationRead])
def list_specializations(db: Session = Depends(get_db)) -> list[SpecializationRead]:
    meta = healthcare_service.healthcare_meta(db)
    return [SpecializationRead(**item) for item in meta["specializations"]]


@router.get("/hospitals", response_model=HospitalListResponse)
def list_hospitals(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=120),
    state: str | None = Query(default=None, max_length=80),
    hospital_type: str | None = Query(default=None, max_length=40),
    verification_status: str | None = Query(
        default=None, pattern="^(unverified|verified|rejected)$"
    ),
    latitude: float | None = Query(default=None, ge=-90, le=90),
    longitude: float | None = Query(default=None, ge=-180, le=180),
    radius_km: float | None = Query(default=None, gt=0, le=500),
    db: Session = Depends(get_db),
) -> HospitalListResponse:
    if (latitude is None) != (longitude is None):
        raise HTTPException(
            status_code=422, detail="latitude and longitude must be provided together"
        )
    if radius_km is not None and latitude is None:
        raise HTTPException(
            status_code=422, detail="radius_km requires latitude and longitude"
        )
    items, total, pages = healthcare_service.list_hospitals(
        db,
        page=page,
        page_size=page_size,
        search=search,
        state=state,
        hospital_type=hospital_type,
        verification_status=verification_status,
        latitude=latitude,
        longitude=longitude,
        radius_km=radius_km,
    )
    return HospitalListResponse(
        items=[HospitalRead(**item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


@router.get("/hospitals/{hospital_id}", response_model=HospitalRead)
def get_hospital(hospital_id: int, db: Session = Depends(get_db)) -> HospitalRead:
    try:
        return HospitalRead(**healthcare_service.get_hospital(db, hospital_id))
    except healthcare_service.HealthcareError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None


@router.get("/doctors", response_model=DoctorListResponse)
def list_doctors(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=120),
    specialization_id: int | None = Query(default=None, ge=1),
    specialization: str | None = Query(default=None, max_length=120),
    hospital_id: int | None = Query(default=None, ge=1),
    verification_status: str | None = Query(
        default=None, pattern="^(unverified|verified|rejected)$"
    ),
    db: Session = Depends(get_db),
) -> DoctorListResponse:
    items, total, pages = healthcare_service.list_doctors(
        db,
        page=page,
        page_size=page_size,
        search=search,
        specialization_id=specialization_id,
        specialization=specialization,
        hospital_id=hospital_id,
        verification_status=verification_status,
    )
    return DoctorListResponse(
        items=[DoctorRead(**item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


@router.get("/doctors/{doctor_id}", response_model=DoctorRead)
def get_doctor(doctor_id: int, db: Session = Depends(get_db)) -> DoctorRead:
    try:
        return DoctorRead(**healthcare_service.get_doctor(db, doctor_id))
    except healthcare_service.HealthcareError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
