"""Healthcare intelligence queries and administrator workflows."""
from __future__ import annotations

import csv
import io
from datetime import datetime

from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.constants import (
    HEALTHCARE_LIVE_UNAVAILABLE,
    OFFICIAL_OPD_DISCLAIMER,
)
from app.models import (
    DataSource,
    Doctor,
    DoctorAffiliation,
    Facility,
    Hospital,
    HospitalDepartment,
    MedicalSpecialization,
    OPDSchedule,
    User,
)
from app.services import audit_service, import_history_service
from app.services.geo_service import haversine_km
from app.utils.dates import utcnow

DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
HEALTHCARE_FACILITY_TYPES = {"Hospital", "Clinic", "Government Hospital", "Government Clinic"}
HOSPITAL_TYPES = [
    "government",
    "private",
    "trust",
    "primary_health_centre",
    "community_health_centre",
    "unknown",
]
MAX_IMPORT_BYTES = 2 * 1024 * 1024
MAX_IMPORT_ROWS = 5000


class HealthcareError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _opd_payload(schedule: OPDSchedule, doctor_name: str | None = None) -> dict:
    return {
        "id": schedule.id,
        "doctor_id": schedule.doctor_id,
        "doctor_name": doctor_name,
        "hospital_id": schedule.hospital_id,
        "day_of_week": schedule.day_of_week,
        "day_name": DAY_NAMES[schedule.day_of_week]
        if 0 <= schedule.day_of_week <= 6
        else "Unknown",
        "start_time": schedule.start_time,
        "end_time": schedule.end_time,
        "room": schedule.room,
        "notes": schedule.notes,
        "effective_from": schedule.effective_from,
        "source_url": schedule.source_url,
        "last_verified_at": schedule.last_verified_at,
    }


def _department_payload(department: HospitalDepartment) -> dict:
    return {
        "id": department.id,
        "name": department.name,
        "description": department.description,
        "source_url": department.source_url,
    }


def _affiliation_payload(
    affiliation: DoctorAffiliation,
    *,
    hospital_name: str | None = None,
    facility_id: int | None = None,
    city: str | None = None,
    state: str | None = None,
    department_name: str | None = None,
) -> dict:
    return {
        "id": affiliation.id,
        "hospital_id": affiliation.hospital_id,
        "hospital_name": hospital_name,
        "facility_id": facility_id,
        "city": city,
        "state": state,
        "department_id": affiliation.department_id,
        "department_name": department_name,
        "role": affiliation.role,
        "is_primary": bool(affiliation.is_primary),
        "verified": bool(affiliation.verified),
        "source_url": affiliation.source_url,
    }


def _affiliations(db: Session, doctor_ids: list[int]) -> dict[int, list[dict]]:
    if not doctor_ids:
        return {}
    rows = (
        db.query(
            DoctorAffiliation,
            Facility.facility_name,
            Facility.id,
            Facility.city,
            Facility.state,
            HospitalDepartment.name,
        )
        .join(Hospital, Hospital.id == DoctorAffiliation.hospital_id)
        .join(Facility, Facility.id == Hospital.facility_id)
        .outerjoin(
            HospitalDepartment, HospitalDepartment.id == DoctorAffiliation.department_id
        )
        .filter(DoctorAffiliation.doctor_id.in_(doctor_ids))
        .order_by(DoctorAffiliation.is_primary.desc(), Hospital.id.asc())
        .all()
    )
    grouped: dict[int, list[dict]] = {doctor_id: [] for doctor_id in doctor_ids}
    for affiliation, name, facility_id, city, state, department_name in rows:
        grouped[affiliation.doctor_id].append(
            _affiliation_payload(
                affiliation,
                hospital_name=name,
                facility_id=facility_id,
                city=city,
                state=state,
                department_name=department_name,
            )
        )
    return grouped


def _opd_by_doctor(db: Session, doctor_ids: list[int]) -> dict[int, list[dict]]:
    if not doctor_ids:
        return {}
    rows = (
        db.query(OPDSchedule)
        .filter(OPDSchedule.doctor_id.in_(doctor_ids))
        .order_by(OPDSchedule.day_of_week.asc(), OPDSchedule.start_time.asc())
        .all()
    )
    grouped: dict[int, list[dict]] = {doctor_id: [] for doctor_id in doctor_ids}
    for schedule in rows:
        grouped.setdefault(schedule.doctor_id, []).append(_opd_payload(schedule))
    return grouped


def _doctor_payload(
    doctor: Doctor,
    specialization_name: str | None,
    source_name: str | None,
    affiliations: list[dict],
    opd: list[dict],
) -> dict:
    return {
        "id": doctor.id,
        "full_name": doctor.full_name,
        "specialization_id": doctor.specialization_id,
        "specialization": specialization_name,
        "registration_number": doctor.registration_number,
        "registration_council": doctor.registration_council,
        "qualifications": doctor.qualifications,
        "experience_years": doctor.experience_years,
        "bio": doctor.bio,
        "languages": doctor.languages,
        "contact_phone": doctor.contact_phone,
        "contact_email": doctor.contact_email,
        "source_url": doctor.source_url,
        "data_source_id": doctor.data_source_id,
        "data_source_name": source_name,
        "external_id": doctor.external_id,
        "data_origin": doctor.data_origin,
        "verification_status": doctor.verification_status,
        "last_verified_at": doctor.last_verified_at,
        "affiliations": affiliations,
        "opd_schedules": opd,
        "created_at": doctor.created_at,
        "updated_at": doctor.updated_at,
    }


def list_hospitals(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
    state: str | None = None,
    hospital_type: str | None = None,
    verification_status: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    radius_km: float | None = None,
    limit: int | None = None,
) -> tuple[list[dict], int, int]:
    query = (
        db.query(Hospital, Facility, DataSource.name)
        .join(Facility, Facility.id == Hospital.facility_id)
        .outerjoin(DataSource, DataSource.id == Hospital.data_source_id)
    )
    if search:
        like = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Facility.facility_name.ilike(like),
                Facility.city.ilike(like),
                Facility.district.ilike(like),
                Facility.state.ilike(like),
                Facility.address.ilike(like),
            )
        )
    if state:
        query = query.filter(Facility.state == state)
    if hospital_type:
        query = query.filter(Hospital.hospital_type == hospital_type)
    if verification_status:
        query = query.filter(Hospital.verification_status == verification_status)
    query = query.order_by(Facility.facility_name.asc(), Hospital.id.asc())

    rows = query.all()
    if radius_km is not None and latitude is not None and longitude is not None:
        filtered: list[tuple] = []
        for row in rows:
            facility = row[1]
            distance = haversine_km(
                latitude, longitude, facility.latitude, facility.longitude
            )
            if distance <= radius_km:
                filtered.append((*row, distance))
        filtered.sort(key=lambda item: item[3])
        rows = [item[:3] for item in filtered]
        distances = {item[0].id: round(item[3], 2) for item in filtered}
    else:
        distances = {}

    total = len(rows)
    if limit is not None:
        rows = rows[:limit]
    else:
        rows = rows[(page - 1) * page_size : page * page_size]

    ids = [hospital.id for hospital, _, _ in rows]
    departments = _department_map(db, ids)
    affiliations = _hospital_affiliations(db, ids)
    opd = _hospital_opd(db, ids)
    items = [
        _hospital_payload(
            hospital,
            facility,
            source_name,
            departments.get(hospital.id, []),
            affiliations.get(hospital.id, []),
            opd.get(hospital.id, []),
            distances.get(hospital.id),
        )
        for hospital, facility, source_name in rows
    ]
    pages = max(1, (total + page_size - 1) // page_size)
    return items, total, pages


def _department_map(db: Session, hospital_ids: list[int]) -> dict[int, list[dict]]:
    if not hospital_ids:
        return {}
    rows = (
        db.query(HospitalDepartment)
        .filter(HospitalDepartment.hospital_id.in_(hospital_ids))
        .order_by(HospitalDepartment.name.asc())
        .all()
    )
    grouped: dict[int, list[dict]] = {}
    for department in rows:
        grouped.setdefault(department.hospital_id, []).append(
            _department_payload(department)
        )
    return grouped


def _hospital_affiliations(db: Session, hospital_ids: list[int]) -> dict[int, list[dict]]:
    if not hospital_ids:
        return {}
    rows = (
        db.query(
            DoctorAffiliation,
            Doctor.full_name,
            HospitalDepartment.name,
        )
        .join(Doctor, Doctor.id == DoctorAffiliation.doctor_id)
        .outerjoin(
            HospitalDepartment, HospitalDepartment.id == DoctorAffiliation.department_id
        )
        .filter(DoctorAffiliation.hospital_id.in_(hospital_ids))
        .order_by(DoctorAffiliation.is_primary.desc(), Doctor.full_name.asc())
        .all()
    )
    grouped: dict[int, list[dict]] = {hospital_id: [] for hospital_id in hospital_ids}
    for affiliation, doctor_name, department_name in rows:
        payload = _affiliation_payload(
            affiliation, department_name=department_name
        )
        payload["hospital_name"] = None
        payload["doctor_name"] = doctor_name
        grouped.setdefault(affiliation.hospital_id, []).append(payload)
    return grouped


def _hospital_opd(db: Session, hospital_ids: list[int]) -> dict[int, list[dict]]:
    if not hospital_ids:
        return {}
    rows = (
        db.query(OPDSchedule, Doctor.full_name)
        .join(Doctor, Doctor.id == OPDSchedule.doctor_id)
        .filter(OPDSchedule.hospital_id.in_(hospital_ids))
        .order_by(OPDSchedule.day_of_week.asc(), OPDSchedule.start_time.asc())
        .all()
    )
    grouped: dict[int, list[dict]] = {hospital_id: [] for hospital_id in hospital_ids}
    for schedule, doctor_name in rows:
        grouped.setdefault(schedule.hospital_id, []).append(
            _opd_payload(schedule, doctor_name)
        )
    return grouped


def _hospital_payload(
    hospital: Hospital,
    facility: Facility,
    source_name: str | None,
    departments: list[dict],
    doctors: list[dict],
    opd: list[dict],
    distance_km: float | None = None,
) -> dict:
    return {
        "id": hospital.id,
        "facility_id": facility.id,
        "facility_name": facility.facility_name,
        "facility_type": facility.facility_type,
        "state": facility.state,
        "district": facility.district,
        "city": facility.city,
        "address": facility.address,
        "latitude": facility.latitude,
        "longitude": facility.longitude,
        "operating_hours": facility.operating_hours,
        "contact_phone": facility.contact_phone,
        "contact_email": facility.contact_email,
        "contact_website": facility.contact_website,
        "hospital_type": hospital.hospital_type,
        "description": hospital.description,
        "beds_total": hospital.beds_total,
        "beds_available": hospital.beds_available,
        "beds_reported_at": hospital.beds_reported_at,
        "emergency_services": hospital.emergency_services,
        "blood_bank": hospital.blood_bank,
        "accreditation": hospital.accreditation,
        "source_url": hospital.source_url or facility.source_url,
        "data_source_id": hospital.data_source_id or facility.data_source_id,
        "data_source_name": source_name or (
            facility.data_source.name if facility.data_source else None
        ),
        "verification_status": hospital.verification_status,
        "data_origin": facility.data_origin,
        "last_verified_at": hospital.last_verified_at,
        "departments": departments,
        "doctors": doctors,
        "opd_schedules": opd,
        "doctor_count": len(doctors),
        "distance_km": distance_km,
        "created_at": hospital.created_at,
        "updated_at": hospital.updated_at,
    }


def get_hospital(db: Session, hospital_id: int) -> dict:
    row = (
        db.query(Hospital, Facility, DataSource.name)
        .join(Facility, Facility.id == Hospital.facility_id)
        .outerjoin(DataSource, DataSource.id == Hospital.data_source_id)
        .filter(Hospital.id == hospital_id)
        .first()
    )
    if row is None:
        raise HealthcareError(404, f"Hospital {hospital_id} was not found")
    hospital, facility, source_name = row
    return _hospital_payload(
        hospital,
        facility,
        source_name,
        _department_map(db, [hospital.id]).get(hospital.id, []),
        _hospital_affiliations(db, [hospital.id]).get(hospital.id, []),
        _hospital_opd(db, [hospital.id]).get(hospital.id, []),
    )


def list_doctors(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
    specialization_id: int | None = None,
    specialization: str | None = None,
    hospital_id: int | None = None,
    verification_status: str | None = None,
    limit: int | None = None,
) -> tuple[list[dict], int, int]:
    query = (
        db.query(Doctor, MedicalSpecialization.name, DataSource.name)
        .outerjoin(
            MedicalSpecialization, MedicalSpecialization.id == Doctor.specialization_id
        )
        .outerjoin(DataSource, DataSource.id == Doctor.data_source_id)
    )
    if search:
        like = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Doctor.full_name.ilike(like),
                Doctor.qualifications.ilike(like),
                Doctor.registration_number.ilike(like),
                MedicalSpecialization.name.ilike(like),
            )
        )
    if specialization_id is not None:
        query = query.filter(Doctor.specialization_id == specialization_id)
    if specialization:
        query = query.filter(MedicalSpecialization.name == specialization)
    if hospital_id is not None:
        query = query.join(
            DoctorAffiliation, DoctorAffiliation.doctor_id == Doctor.id
        ).filter(DoctorAffiliation.hospital_id == hospital_id)
    if verification_status:
        query = query.filter(Doctor.verification_status == verification_status)
    query = query.order_by(Doctor.full_name.asc(), Doctor.id.asc())

    total = query.count()
    if limit is not None:
        rows = query.limit(limit).all()
    else:
        rows = query.offset((page - 1) * page_size).limit(page_size).all()
    ids = [doctor.id for doctor, _, _ in rows]
    affiliations = _affiliations(db, ids)
    opd = _opd_by_doctor(db, ids)
    items = [
        _doctor_payload(
            doctor,
            specialization_name,
            source_name,
            affiliations.get(doctor.id, []),
            opd.get(doctor.id, []),
        )
        for doctor, specialization_name, source_name in rows
    ]
    pages = max(1, (total + page_size - 1) // page_size)
    return items, total, pages


def get_doctor(db: Session, doctor_id: int) -> dict:
    row = (
        db.query(Doctor, MedicalSpecialization.name, DataSource.name)
        .outerjoin(
            MedicalSpecialization, MedicalSpecialization.id == Doctor.specialization_id
        )
        .outerjoin(DataSource, DataSource.id == Doctor.data_source_id)
        .filter(Doctor.id == doctor_id)
        .first()
    )
    if row is None:
        raise HealthcareError(404, f"Doctor {doctor_id} was not found")
    doctor, specialization_name, source_name = row
    return _doctor_payload(
        doctor,
        specialization_name,
        source_name,
        _affiliations(db, [doctor.id]).get(doctor.id, []),
        _opd_by_doctor(db, [doctor.id]).get(doctor.id, []),
    )


def healthcare_meta(db: Session) -> dict:
    specializations = [
        {
            "id": specialization.id,
            "name": specialization.name,
            "description": specialization.description,
            "doctor_count": int(count),
        }
        for specialization, count in db.query(
            MedicalSpecialization, func.count(Doctor.id)
        )
        .outerjoin(Doctor, Doctor.specialization_id == MedicalSpecialization.id)
        .group_by(MedicalSpecialization.id)
        .order_by(MedicalSpecialization.name.asc())
        .all()
    ]
    total_doctors = db.query(func.count(Doctor.id)).scalar() or 0
    verified = (
        db.query(func.count(Doctor.id))
        .filter(Doctor.verification_status == "verified")
        .scalar()
        or 0
    )
    return {
        "specializations": specializations,
        "hospital_types": HOSPITAL_TYPES,
        "opd_disclaimer": OFFICIAL_OPD_DISCLAIMER,
        "live_availability_message": HEALTHCARE_LIVE_UNAVAILABLE,
        "total_hospitals": int(db.query(func.count(Hospital.id)).scalar() or 0),
        "total_doctors": int(total_doctors),
        "verified_doctors": int(verified),
    }


def ensure_hospital_profile(db: Session, facility: Facility) -> Hospital:
    existing = db.query(Hospital).filter(Hospital.facility_id == facility.id).first()
    if existing is not None:
        return existing
    profile = Hospital(
        facility_id=facility.id,
        hospital_type="unknown",
        source_url=facility.source_url,
        data_source_id=facility.data_source_id,
        external_id=None,
        verification_status="unverified",
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    db.add(profile)
    db.flush()
    return profile


def create_hospital_profile(
    db: Session, values: dict, *, actor: User, ip_address: str | None = None
) -> dict:
    facility = db.get(Facility, values["facility_id"])
    if facility is None:
        raise HealthcareError(404, f"Facility {values['facility_id']} was not found")
    if facility.facility_type not in HEALTHCARE_FACILITY_TYPES:
        raise HealthcareError(
            422,
            "A hospital profile can only be linked to a facility whose category is "
            + ", ".join(sorted(HEALTHCARE_FACILITY_TYPES)),
        )
    if db.query(Hospital.id).filter(Hospital.facility_id == facility.id).first():
        raise HealthcareError(409, "This facility already has a hospital profile")
    if values.get("hospital_type") not in HOSPITAL_TYPES:
        raise HealthcareError(422, f"hospital_type must be one of: {', '.join(HOSPITAL_TYPES)}")
    data_source_id = values.get("data_source_id")
    if data_source_id is not None and db.get(DataSource, data_source_id) is None:
        raise HealthcareError(404, f"Data source {data_source_id} was not found")
    profile = Hospital(
        facility_id=facility.id,
        hospital_type=values.get("hospital_type", "unknown"),
        description=values.get("description"),
        beds_total=values.get("beds_total"),
        beds_available=values.get("beds_available"),
        beds_reported_at=utcnow() if values.get("beds_available") is not None else None,
        emergency_services=values.get("emergency_services"),
        blood_bank=values.get("blood_bank"),
        accreditation=values.get("accreditation"),
        source_url=values.get("source_url"),
        data_source_id=data_source_id,
        external_id=values.get("external_id"),
        verification_status="unverified",
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    db.add(profile)
    audit_service.record(
        db,
        "hospital_profile_created",
        actor=actor,
        target_type="hospital",
        target_id=facility.id,
        detail=f"Created hospital profile for {facility.facility_name}",
        ip_address=ip_address,
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HealthcareError(409, "A hospital profile already exists for this facility") from None
    db.refresh(profile)
    return get_hospital(db, profile.id)


def update_hospital_profile(
    db: Session,
    hospital_id: int,
    values: dict,
    *,
    actor: User,
    ip_address: str | None = None,
) -> dict:
    profile = db.get(Hospital, hospital_id)
    if profile is None:
        raise HealthcareError(404, f"Hospital {hospital_id} was not found")
    if "hospital_type" in values and values["hospital_type"] not in HOSPITAL_TYPES:
        raise HealthcareError(422, f"hospital_type must be one of: {', '.join(HOSPITAL_TYPES)}")
    for field, value in values.items():
        if field == "beds_available":
            profile.beds_reported_at = utcnow() if value is not None else None
        setattr(profile, field, value)
    profile.updated_at = utcnow()
    audit_service.record(
        db,
        "hospital_profile_updated",
        actor=actor,
        target_type="hospital",
        target_id=hospital_id,
        detail=f"Updated hospital profile {hospital_id}: {', '.join(sorted(values))}",
        ip_address=ip_address,
    )
    db.commit()
    return get_hospital(db, hospital_id)


def verify_hospital(
    db: Session,
    hospital_id: int,
    *,
    action: str,
    note: str | None,
    actor: User,
    ip_address: str | None = None,
) -> dict:
    profile = db.get(Hospital, hospital_id)
    if profile is None:
        raise HealthcareError(404, f"Hospital {hospital_id} was not found")
    profile.verification_status = "verified" if action == "verify" else "rejected"
    profile.last_verified_at = utcnow()
    audit_service.record(
        db,
        "hospital_verified" if action == "verify" else "hospital_rejected",
        actor=actor,
        target_type="hospital",
        target_id=hospital_id,
        detail=(note or "")[:1000] or None,
        ip_address=ip_address,
    )
    db.commit()
    return get_hospital(db, hospital_id)


def create_specialization(
    db: Session, values: dict, *, actor: User, ip_address: str | None = None
) -> dict:
    name = values["name"].strip()
    if db.query(MedicalSpecialization.id).filter(
        func.lower(MedicalSpecialization.name) == name.casefold()
    ).first():
        raise HealthcareError(409, f"A specialization named '{name}' already exists")
    item = MedicalSpecialization(
        name=name, description=values.get("description"), created_at=utcnow()
    )
    db.add(item)
    audit_service.record(
        db,
        "specialization_created",
        actor=actor,
        target_type="medical_specialization",
        target_id=item.id,
        detail=f"Created specialization '{name}'",
        ip_address=ip_address,
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HealthcareError(409, "A specialization with this name already exists") from None
    db.refresh(item)
    return {
        "id": item.id,
        "name": item.name,
        "description": item.description,
        "doctor_count": 0,
    }


def _validate_doctor_refs(db: Session, values: dict) -> None:
    if values.get("specialization_id") is not None:
        if db.get(MedicalSpecialization, values["specialization_id"]) is None:
            raise HealthcareError(404, "The selected specialization was not found")
    if values.get("data_source_id") is not None:
        if db.get(DataSource, values["data_source_id"]) is None:
            raise HealthcareError(404, "The selected data source was not found")


def create_doctor(
    db: Session, values: dict, *, actor: User, ip_address: str | None = None
) -> dict:
    _validate_doctor_refs(db, values)
    data_source_id = values.get("data_source_id")
    data_origin = "admin"
    if data_source_id is not None:
        source = db.get(DataSource, data_source_id)
        data_origin = "authorized_feed" if source and source.kind == "authorized_feed" else "open_data"
    doctor = Doctor(
        full_name=values["full_name"],
        specialization_id=values.get("specialization_id"),
        registration_number=values.get("registration_number"),
        registration_council=values.get("registration_council"),
        qualifications=values.get("qualifications"),
        experience_years=values.get("experience_years"),
        bio=values.get("bio"),
        languages=values.get("languages"),
        contact_phone=values.get("contact_phone"),
        contact_email=values.get("contact_email"),
        source_url=values.get("source_url"),
        data_source_id=data_source_id,
        external_id=values.get("external_id"),
        data_origin=data_origin,
        verification_status="unverified",
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    db.add(doctor)
    audit_service.record(
        db,
        "doctor_created",
        actor=actor,
        target_type="doctor",
        target_id=doctor.id,
        detail=f"Created doctor record for {doctor.full_name}",
        ip_address=ip_address,
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HealthcareError(
            409, "A doctor with the same external id already exists for this data source"
        ) from None
    db.refresh(doctor)
    return get_doctor(db, doctor.id)


def update_doctor(
    db: Session,
    doctor_id: int,
    values: dict,
    *,
    actor: User,
    ip_address: str | None = None,
) -> dict:
    doctor = db.get(Doctor, doctor_id)
    if doctor is None:
        raise HealthcareError(404, f"Doctor {doctor_id} was not found")
    _validate_doctor_refs(db, values)
    verification = values.pop("verification_status", None)
    for field, value in values.items():
        setattr(doctor, field, value)
    if verification is not None:
        doctor.verification_status = verification
        doctor.last_verified_at = utcnow()
    doctor.updated_at = utcnow()
    audit_service.record(
        db,
        "doctor_updated",
        actor=actor,
        target_type="doctor",
        target_id=doctor_id,
        detail=f"Updated doctor {doctor_id}: {', '.join(sorted(values))}"
        + (f"; verification={verification}" if verification else ""),
        ip_address=ip_address,
    )
    db.commit()
    return get_doctor(db, doctor_id)


def verify_doctor(
    db: Session,
    doctor_id: int,
    *,
    action: str,
    note: str | None,
    actor: User,
    ip_address: str | None = None,
) -> dict:
    doctor = db.get(Doctor, doctor_id)
    if doctor is None:
        raise HealthcareError(404, f"Doctor {doctor_id} was not found")
    doctor.verification_status = "verified" if action == "verify" else "rejected"
    doctor.last_verified_at = utcnow()
    doctor.updated_at = utcnow()
    audit_service.record(
        db,
        "doctor_verified" if action == "verify" else "doctor_rejected",
        actor=actor,
        target_type="doctor",
        target_id=doctor_id,
        detail=(note or "")[:1000] or None,
        ip_address=ip_address,
    )
    db.commit()
    return get_doctor(db, doctor_id)


def add_affiliation(
    db: Session,
    doctor_id: int,
    values: dict,
    *,
    actor: User,
    ip_address: str | None = None,
) -> dict:
    if db.get(Doctor, doctor_id) is None:
        raise HealthcareError(404, f"Doctor {doctor_id} was not found")
    if db.get(Hospital, values["hospital_id"]) is None:
        raise HealthcareError(404, "The selected hospital was not found")
    if values.get("department_id") is not None:
        department = db.get(HospitalDepartment, values["department_id"])
        if department is None or department.hospital_id != values["hospital_id"]:
            raise HealthcareError(422, "The department does not belong to this hospital")
    existing = (
        db.query(DoctorAffiliation)
        .filter(
            DoctorAffiliation.doctor_id == doctor_id,
            DoctorAffiliation.hospital_id == values["hospital_id"],
        )
        .first()
    )
    if existing is not None:
        raise HealthcareError(409, "This doctor is already affiliated with that hospital")
    if values.get("is_primary"):
        db.query(DoctorAffiliation).filter(
            DoctorAffiliation.doctor_id == doctor_id,
            DoctorAffiliation.is_primary.is_(True),
        ).update({DoctorAffiliation.is_primary: False}, synchronize_session=False)
    affiliation = DoctorAffiliation(
        doctor_id=doctor_id,
        hospital_id=values["hospital_id"],
        department_id=values.get("department_id"),
        role=values.get("role"),
        is_primary=bool(values.get("is_primary")),
        verified=bool(values.get("verified")),
        source_url=values.get("source_url"),
        created_at=utcnow(),
    )
    db.add(affiliation)
    audit_service.record(
        db,
        "doctor_affiliation_created",
        actor=actor,
        target_type="doctor",
        target_id=doctor_id,
        detail=f"Affiliated doctor {doctor_id} with hospital {values['hospital_id']}",
        ip_address=ip_address,
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HealthcareError(409, "This affiliation already exists") from None
    db.refresh(affiliation)
    return get_doctor(db, doctor_id)


def create_opd_schedule(
    db: Session, values: dict, *, actor: User, ip_address: str | None = None
) -> dict:
    if db.get(Doctor, values["doctor_id"]) is None:
        raise HealthcareError(404, "The selected doctor was not found")
    if db.get(Hospital, values["hospital_id"]) is None:
        raise HealthcareError(404, "The selected hospital was not found")
    affiliation = (
        db.query(DoctorAffiliation.id)
        .filter(
            DoctorAffiliation.doctor_id == values["doctor_id"],
            DoctorAffiliation.hospital_id == values["hospital_id"],
        )
        .first()
    )
    if affiliation is None:
        raise HealthcareError(
            422, "Create a doctor affiliation with this hospital before adding OPD hours"
        )
    schedule = OPDSchedule(
        doctor_id=values["doctor_id"],
        hospital_id=values["hospital_id"],
        day_of_week=values["day_of_week"],
        start_time=values["start_time"],
        end_time=values["end_time"],
        room=values.get("room"),
        notes=values.get("notes"),
        effective_from=values.get("effective_from"),
        source_url=values.get("source_url"),
        last_verified_at=utcnow(),
        created_at=utcnow(),
    )
    db.add(schedule)
    audit_service.record(
        db,
        "opd_schedule_created",
        actor=actor,
        target_type="doctor",
        target_id=values["doctor_id"],
        detail=f"Added OPD schedule on day {values['day_of_week']}",
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(schedule)
    return _opd_payload(schedule)


def delete_opd_schedule(
    db: Session, schedule_id: int, *, actor: User, ip_address: str | None = None
) -> None:
    schedule = db.get(OPDSchedule, schedule_id)
    if schedule is None:
        raise HealthcareError(404, f"OPD schedule {schedule_id} was not found")
    db.delete(schedule)
    audit_service.record(
        db,
        "opd_schedule_deleted",
        actor=actor,
        target_type="opd_schedule",
        target_id=schedule_id,
        detail="Deleted an OPD schedule entry",
        ip_address=ip_address,
    )
    db.commit()


def _parse_int(value: str | None) -> int | None:
    if value is None or not value.strip():
        return None
    try:
        return int(value.strip())
    except ValueError:
        return None


def _specialization_by_name(db: Session, name: str | None) -> MedicalSpecialization | None:
    if not name or not name.strip():
        return None
    return (
        db.query(MedicalSpecialization)
        .filter(func.lower(MedicalSpecialization.name) == name.strip().casefold())
        .first()
    )


def _import_rows(
    db: Session, filename: str, content: bytes, source: DataSource | None
) -> list[dict]:
    if len(content) > MAX_IMPORT_BYTES:
        raise HealthcareError(422, "Doctor import files must be 2 MB or smaller")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HealthcareError(422, "Doctor import files must be UTF-8 CSV") from None
    reader = csv.DictReader(io.StringIO(text))
    required = {"full_name"}
    headers = {header.strip().lower() for header in (reader.fieldnames or [])}
    if not required <= headers:
        raise HealthcareError(422, "Doctor CSV requires a full_name column")
    rows: list[dict] = []
    for index, raw in enumerate(reader, start=2):
        if len(rows) >= MAX_IMPORT_ROWS:
            raise HealthcareError(422, f"At most {MAX_IMPORT_ROWS} doctor rows per import")
        row = {str(key).strip().lower(): (value or "").strip() for key, value in raw.items() if key}
        errors: list[str] = []
        full_name = row.get("full_name", "")
        if len(full_name) < 2:
            errors.append("full_name is required")
        specialization = _specialization_by_name(db, row.get("specialization"))
        if row.get("specialization") and specialization is None:
            errors.append(
                f"unknown specialization '{row['specialization']}'; create it first"
            )
        hospital_id = _parse_int(row.get("hospital_id"))
        if row.get("hospital_id") and hospital_id is None:
            errors.append("hospital_id must be an integer")
        if hospital_id is not None and db.get(Hospital, hospital_id) is None:
            errors.append(f"hospital profile {hospital_id} was not found")
        experience = _parse_int(row.get("experience_years"))
        if row.get("experience_years") and experience is None:
            errors.append("experience_years must be an integer")
        external_id = row.get("external_id") or None
        status = "valid"
        duplicate_of = None
        if not errors and source is not None and external_id:
            existing = (
                db.query(Doctor)
                .filter(
                    Doctor.data_source_id == source.id, Doctor.external_id == external_id
                )
                .first()
            )
            if existing is not None:
                status = "duplicate"
                duplicate_of = existing.id
        if not errors and source is None and row.get("registration_number"):
            existing = (
                db.query(Doctor)
                .filter(
                    Doctor.registration_number == row["registration_number"],
                    Doctor.data_source_id.is_(None),
                )
                .first()
            )
            if existing is not None:
                status = "duplicate"
                duplicate_of = existing.id
        values = {
            "full_name": full_name,
            "specialization_id": specialization.id if specialization else None,
            "registration_number": row.get("registration_number") or None,
            "registration_council": row.get("registration_council") or None,
            "qualifications": row.get("qualifications") or None,
            "experience_years": experience,
            "bio": row.get("bio") or None,
            "languages": row.get("languages") or None,
            "contact_phone": row.get("contact_phone") or None,
            "contact_email": row.get("contact_email") or None,
            "source_url": row.get("source_url") or None,
            "external_id": external_id,
            "hospital_id": hospital_id,
        }
        rows.append(
            {
                "row_number": index,
                "status": "error" if errors else status,
                "errors": errors,
                "values": values,
                "duplicate_of": duplicate_of,
            }
        )
    return rows


def _summary(rows: list[dict]) -> dict:
    return {
        "total": len(rows),
        "accepted": sum(1 for row in rows if row["status"] == "valid"),
        "duplicates": sum(1 for row in rows if row["status"] == "duplicate"),
        "rejected": sum(1 for row in rows if row["status"] == "error"),
    }


def preview_doctor_import(
    db: Session,
    *,
    filename: str,
    content: bytes,
    source_id: int | None = None,
) -> dict:
    source = db.get(DataSource, source_id) if source_id is not None else None
    if source_id is not None and source is None:
        raise HealthcareError(404, f"Data source {source_id} was not found")
    rows = _import_rows(db, filename, content, source)
    return {"filename": filename, "summary": _summary(rows), "rows": rows}


def commit_doctor_import(
    db: Session,
    *,
    filename: str,
    content: bytes,
    actor: User,
    source_id: int | None = None,
    ip_address: str | None = None,
) -> dict:
    source = db.get(DataSource, source_id) if source_id is not None else None
    if source_id is not None and source is None:
        raise HealthcareError(404, f"Data source {source_id} was not found")
    rows = _import_rows(db, filename, content, source)
    data_origin = "admin"
    if source is not None:
        data_origin = "authorized_feed" if source.kind == "authorized_feed" else "open_data"
    created: list[Doctor] = []
    for row in rows:
        if row["status"] != "valid":
            continue
        values = dict(row["values"])
        hospital_id = values.pop("hospital_id", None)
        doctor = Doctor(
            **values,
            data_source_id=source.id if source else None,
            data_origin=data_origin,
            verification_status="unverified",
            created_at=utcnow(),
            updated_at=utcnow(),
        )
        db.add(doctor)
        db.flush()
        if hospital_id is not None:
            db.add(
                DoctorAffiliation(
                    doctor_id=doctor.id,
                    hospital_id=hospital_id,
                    is_primary=True,
                    verified=False,
                    created_at=utcnow(),
                )
            )
        created.append(doctor)
    summary = _summary(rows)
    import_history_service.record_run(
        db,
        source_id=source.id if source else None,
        kind="doctor_csv",
        status="succeeded" if not summary["rejected"] else "partial",
        actor=actor,
        filename=filename,
        total=summary["total"],
        accepted=len(created),
        duplicates=summary["duplicates"],
        rejected=summary["rejected"],
        message=f"{len(created)} doctors imported",
        issues=[
            {
                "row_number": row["row_number"],
                "status": row["status"],
                "errors": row["errors"],
            }
            for row in rows
            if row["status"] != "valid"
        ],
    )
    audit_service.record(
        db,
        "doctor_import_committed",
        actor=actor,
        target_type="doctor",
        detail=f"Imported {len(created)} doctors from {filename}",
        ip_address=ip_address,
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HealthcareError(409, "Import conflicted with an existing record; nothing was written") from None
    return {
        "filename": filename,
        "summary": summary,
        "created_ids": [doctor.id for doctor in created],
        "issues": [row for row in rows if row["status"] != "valid"],
    }
