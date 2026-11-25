"""Administrator healthcare workflows: profiles, doctors, OPD and imports."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.api.uploads import read_upload_limited
from app.database.session import get_db
from app.models import User
from app.schemas.healthcare import (
    DoctorAffiliationCreate,
    DoctorCreate,
    DoctorImportPreview,
    DoctorImportResult,
    DoctorRead,
    DoctorUpdate,
    HospitalProfileCreate,
    HospitalProfileUpdate,
    HospitalRead,
    OPDScheduleCreate,
    OPDScheduleRead,
    SpecializationCreate,
    SpecializationRead,
    VerificationDecision,
)
from app.services import healthcare_service
from app.services.audit_service import client_ip

router = APIRouter(
    prefix="/admin/healthcare",
    tags=["Administrator"],
    dependencies=[Depends(require_admin)],
)


def _raise(exc: healthcare_service.HealthcareError) -> None:
    raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None


@router.post(
    "/specializations",
    response_model=SpecializationRead,
    status_code=status.HTTP_201_CREATED,
)
def create_specialization(
    payload: SpecializationCreate,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> SpecializationRead:
    try:
        result = healthcare_service.create_specialization(
            db,
            payload.model_dump(),
            actor=admin,
            ip_address=client_ip(request),
        )
    except healthcare_service.HealthcareError as exc:
        _raise(exc)
    return SpecializationRead(**result)


@router.post(
    "/hospitals",
    response_model=HospitalRead,
    status_code=status.HTTP_201_CREATED,
)
def create_hospital(
    payload: HospitalProfileCreate,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> HospitalRead:
    try:
        result = healthcare_service.create_hospital_profile(
            db,
            payload.model_dump(),
            actor=admin,
            ip_address=client_ip(request),
        )
    except healthcare_service.HealthcareError as exc:
        _raise(exc)
    return HospitalRead(**result)


@router.put("/hospitals/{hospital_id}", response_model=HospitalRead)
def update_hospital(
    hospital_id: int,
    payload: HospitalProfileUpdate,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> HospitalRead:
    try:
        result = healthcare_service.update_hospital_profile(
            db,
            hospital_id,
            payload.model_dump(exclude_unset=True),
            actor=admin,
            ip_address=client_ip(request),
        )
    except healthcare_service.HealthcareError as exc:
        _raise(exc)
    return HospitalRead(**result)


@router.post("/hospitals/{hospital_id}/verification", response_model=HospitalRead)
def verify_hospital(
    hospital_id: int,
    payload: VerificationDecision,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> HospitalRead:
    try:
        result = healthcare_service.verify_hospital(
            db,
            hospital_id,
            action=payload.action,
            note=payload.note,
            actor=admin,
            ip_address=client_ip(request),
        )
    except healthcare_service.HealthcareError as exc:
        _raise(exc)
    return HospitalRead(**result)


@router.post(
    "/doctors",
    response_model=DoctorRead,
    status_code=status.HTTP_201_CREATED,
)
def create_doctor(
    payload: DoctorCreate,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> DoctorRead:
    try:
        result = healthcare_service.create_doctor(
            db,
            payload.model_dump(),
            actor=admin,
            ip_address=client_ip(request),
        )
    except healthcare_service.HealthcareError as exc:
        _raise(exc)
    return DoctorRead(**result)


@router.put("/doctors/{doctor_id}", response_model=DoctorRead)
def update_doctor(
    doctor_id: int,
    payload: DoctorUpdate,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> DoctorRead:
    try:
        result = healthcare_service.update_doctor(
            db,
            doctor_id,
            payload.model_dump(exclude_unset=True),
            actor=admin,
            ip_address=client_ip(request),
        )
    except healthcare_service.HealthcareError as exc:
        _raise(exc)
    return DoctorRead(**result)


@router.post("/doctors/{doctor_id}/verification", response_model=DoctorRead)
def verify_doctor(
    doctor_id: int,
    payload: VerificationDecision,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> DoctorRead:
    try:
        result = healthcare_service.verify_doctor(
            db,
            doctor_id,
            action=payload.action,
            note=payload.note,
            actor=admin,
            ip_address=client_ip(request),
        )
    except healthcare_service.HealthcareError as exc:
        _raise(exc)
    return DoctorRead(**result)


@router.post("/doctors/{doctor_id}/affiliations", response_model=DoctorRead)
def add_affiliation(
    doctor_id: int,
    payload: DoctorAffiliationCreate,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> DoctorRead:
    try:
        result = healthcare_service.add_affiliation(
            db,
            doctor_id,
            payload.model_dump(),
            actor=admin,
            ip_address=client_ip(request),
        )
    except healthcare_service.HealthcareError as exc:
        _raise(exc)
    return DoctorRead(**result)


@router.post(
    "/opd-schedules",
    response_model=OPDScheduleRead,
    status_code=status.HTTP_201_CREATED,
)
def create_opd_schedule(
    payload: OPDScheduleCreate,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> OPDScheduleRead:
    try:
        result = healthcare_service.create_opd_schedule(
            db,
            payload.model_dump(),
            actor=admin,
            ip_address=client_ip(request),
        )
    except healthcare_service.HealthcareError as exc:
        _raise(exc)
    return OPDScheduleRead(**result)


@router.delete("/opd-schedules/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_opd_schedule(
    schedule_id: int,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> Response:
    try:
        healthcare_service.delete_opd_schedule(
            db,
            schedule_id,
            actor=admin,
            ip_address=client_ip(request),
        )
    except healthcare_service.HealthcareError as exc:
        _raise(exc)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/doctors/import/preview", response_model=DoctorImportPreview)
async def preview_doctor_import(
    file: UploadFile = File(...),
    source_id: int | None = Form(default=None),
    db: Session = Depends(get_db),
) -> DoctorImportPreview:
    content = await read_upload_limited(
        file, max_bytes=healthcare_service.MAX_IMPORT_BYTES
    )
    try:
        result = healthcare_service.preview_doctor_import(
            db,
            filename=file.filename or "doctors.csv",
            content=content,
            source_id=source_id,
        )
    except healthcare_service.HealthcareError as exc:
        _raise(exc)
    return DoctorImportPreview(**result)


@router.post(
    "/doctors/import",
    response_model=DoctorImportResult,
    status_code=status.HTTP_201_CREATED,
)
async def commit_doctor_import(
    request: Request,
    file: UploadFile = File(...),
    source_id: int | None = Form(default=None),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> DoctorImportResult:
    content = await read_upload_limited(
        file, max_bytes=healthcare_service.MAX_IMPORT_BYTES
    )
    try:
        result = healthcare_service.commit_doctor_import(
            db,
            filename=file.filename or "doctors.csv",
            content=content,
            actor=admin,
            source_id=source_id,
            ip_address=client_ip(request),
        )
    except healthcare_service.HealthcareError as exc:
        _raise(exc)
    return DoctorImportResult(**result)
