"""Healthcare API schemas."""
from __future__ import annotations

from datetime import date, datetime
from urllib.parse import urlparse

from pydantic import BaseModel, Field, field_validator


def _url(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("must be a valid http(s) URL")
    return cleaned


class SpecializationRead(BaseModel):
    id: int
    name: str
    description: str | None = None
    doctor_count: int = 0


class SpecializationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)

    @field_validator("name")
    @classmethod
    def _strip(cls, value: str) -> str:
        return " ".join(value.split())


class HospitalDepartmentRead(BaseModel):
    id: int
    name: str
    description: str | None = None
    source_url: str | None = None


class OPDScheduleRead(BaseModel):
    id: int
    doctor_id: int
    doctor_name: str | None = None
    hospital_id: int
    day_of_week: int
    day_name: str
    start_time: str
    end_time: str
    room: str | None = None
    notes: str | None = None
    effective_from: date | None = None
    source_url: str | None = None
    last_verified_at: datetime | None = None


class OPDScheduleCreate(BaseModel):
    doctor_id: int
    hospital_id: int
    day_of_week: int = Field(ge=0, le=6)
    start_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    end_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    room: str | None = Field(default=None, max_length=80)
    notes: str | None = Field(default=None, max_length=300)
    effective_from: date | None = None
    source_url: str | None = Field(default=None, max_length=500)

    @field_validator("source_url")
    @classmethod
    def _url(cls, value: str | None) -> str | None:
        return _url(value)

    @field_validator("end_time")
    @classmethod
    def _order(cls, value: str, info) -> str:  # noqa: ANN001
        start = info.data.get("start_time")
        if start and value <= start:
            raise ValueError("end_time must be later than start_time")
        return value


class DoctorAffiliationRead(BaseModel):
    id: int
    hospital_id: int
    hospital_name: str | None = None
    doctor_name: str | None = None
    facility_id: int | None = None
    city: str | None = None
    state: str | None = None
    department_id: int | None = None
    department_name: str | None = None
    role: str | None = None
    is_primary: bool = False
    verified: bool = False
    source_url: str | None = None


class DoctorRead(BaseModel):
    id: int
    full_name: str
    specialization_id: int | None = None
    specialization: str | None = None
    registration_number: str | None = None
    registration_council: str | None = None
    qualifications: str | None = None
    experience_years: int | None = None
    bio: str | None = None
    languages: str | None = None
    contact_phone: str | None = None
    contact_email: str | None = None
    source_url: str | None = None
    data_source_id: int | None = None
    data_source_name: str | None = None
    external_id: str | None = None
    data_origin: str
    verification_status: str
    last_verified_at: datetime | None = None
    affiliations: list[DoctorAffiliationRead] = Field(default_factory=list)
    opd_schedules: list[OPDScheduleRead] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class HospitalRead(BaseModel):
    id: int
    facility_id: int
    facility_name: str
    facility_type: str
    state: str
    district: str
    city: str
    address: str
    latitude: float
    longitude: float
    operating_hours: str
    contact_phone: str | None = None
    contact_email: str | None = None
    contact_website: str | None = None
    hospital_type: str
    description: str | None = None
    beds_total: int | None = None
    beds_available: int | None = None
    beds_reported_at: datetime | None = None
    emergency_services: bool | None = None
    blood_bank: bool | None = None
    accreditation: str | None = None
    source_url: str | None = None
    data_source_id: int | None = None
    data_source_name: str | None = None
    verification_status: str
    data_origin: str
    last_verified_at: datetime | None = None
    departments: list[HospitalDepartmentRead] = Field(default_factory=list)
    doctors: list[DoctorAffiliationRead] = Field(default_factory=list)
    opd_schedules: list[OPDScheduleRead] = Field(default_factory=list)
    doctor_count: int = 0
    distance_km: float | None = None
    created_at: datetime
    updated_at: datetime


class HospitalListResponse(BaseModel):
    items: list[HospitalRead]
    total: int
    page: int
    page_size: int
    pages: int


class DoctorListResponse(BaseModel):
    items: list[DoctorRead]
    total: int
    page: int
    page_size: int
    pages: int


class HospitalProfileCreate(BaseModel):
    facility_id: int
    hospital_type: str = Field(default="unknown", max_length=40)
    description: str | None = Field(default=None, max_length=4000)
    beds_total: int | None = Field(default=None, ge=0, le=1_000_000)
    beds_available: int | None = Field(default=None, ge=0, le=1_000_000)
    emergency_services: bool | None = None
    blood_bank: bool | None = None
    accreditation: str | None = Field(default=None, max_length=200)
    source_url: str | None = Field(default=None, max_length=500)
    data_source_id: int | None = None
    external_id: str | None = Field(default=None, max_length=120)

    @field_validator("source_url")
    @classmethod
    def _url(cls, value: str | None) -> str | None:
        return _url(value)


class HospitalProfileUpdate(BaseModel):
    hospital_type: str | None = Field(default=None, max_length=40)
    description: str | None = Field(default=None, max_length=4000)
    beds_total: int | None = Field(default=None, ge=0, le=1_000_000)
    beds_available: int | None = Field(default=None, ge=0, le=1_000_000)
    emergency_services: bool | None = None
    blood_bank: bool | None = None
    accreditation: str | None = Field(default=None, max_length=200)
    source_url: str | None = Field(default=None, max_length=500)

    @field_validator("source_url")
    @classmethod
    def _url(cls, value: str | None) -> str | None:
        return _url(value)


class DoctorCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    specialization_id: int | None = None
    registration_number: str | None = Field(default=None, max_length=80)
    registration_council: str | None = Field(default=None, max_length=160)
    qualifications: str | None = Field(default=None, max_length=300)
    experience_years: int | None = Field(default=None, ge=0, le=80)
    bio: str | None = Field(default=None, max_length=4000)
    languages: str | None = Field(default=None, max_length=200)
    contact_phone: str | None = Field(default=None, max_length=40)
    contact_email: str | None = Field(default=None, max_length=200)
    source_url: str | None = Field(default=None, max_length=500)
    data_source_id: int | None = None
    external_id: str | None = Field(default=None, max_length=120)

    @field_validator("full_name")
    @classmethod
    def _name(cls, value: str) -> str:
        return " ".join(value.split())

    @field_validator("source_url")
    @classmethod
    def _url(cls, value: str | None) -> str | None:
        return _url(value)


class DoctorUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    specialization_id: int | None = None
    registration_number: str | None = Field(default=None, max_length=80)
    registration_council: str | None = Field(default=None, max_length=160)
    qualifications: str | None = Field(default=None, max_length=300)
    experience_years: int | None = Field(default=None, ge=0, le=80)
    bio: str | None = Field(default=None, max_length=4000)
    languages: str | None = Field(default=None, max_length=200)
    contact_phone: str | None = Field(default=None, max_length=40)
    contact_email: str | None = Field(default=None, max_length=200)
    source_url: str | None = Field(default=None, max_length=500)
    verification_status: str | None = Field(
        default=None, pattern="^(unverified|verified|rejected)$"
    )

    @field_validator("source_url")
    @classmethod
    def _url(cls, value: str | None) -> str | None:
        return _url(value)


class DoctorAffiliationCreate(BaseModel):
    hospital_id: int
    department_id: int | None = None
    role: str | None = Field(default=None, max_length=120)
    is_primary: bool = False
    verified: bool = False
    source_url: str | None = Field(default=None, max_length=500)


class VerificationDecision(BaseModel):
    action: str = Field(pattern="^(verify|reject)$")
    note: str | None = Field(default=None, max_length=500)


class DoctorImportRow(BaseModel):
    row_number: int
    status: str
    errors: list[str] = Field(default_factory=list)
    values: dict | None = None
    duplicate_of: int | None = None


class DoctorImportPreview(BaseModel):
    filename: str
    summary: dict
    rows: list[DoctorImportRow]


class DoctorImportResult(BaseModel):
    filename: str
    summary: dict
    created_ids: list[int] = Field(default_factory=list)
    issues: list[DoctorImportRow] = Field(default_factory=list)


class HealthcareMeta(BaseModel):
    specializations: list[SpecializationRead]
    hospital_types: list[str]
    opd_disclaimer: str
    live_availability_message: str
    total_hospitals: int
    total_doctors: int
    verified_doctors: int
