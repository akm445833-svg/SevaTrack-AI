"""Secure CSV/JSON facility import with row-level validation and duplicate detection."""
from __future__ import annotations

import csv
import io
import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from app.core.constants import DATA_ORIGINS, FACILITY_TYPES
from app.models import Facility

MAX_IMPORT_BYTES = 5 * 1024 * 1024
MAX_IMPORT_ROWS = 5000
REQUIRED_FIELDS = [
    "facility_name",
    "facility_type",
    "state",
    "district",
    "city",
    "latitude",
    "longitude",
]
MAX_URL_LENGTH = 500
PIN_PATTERN = re.compile(r"^[1-9][0-9]{5}$")


class ImportRequestError(Exception):
    """A file-level import problem that should be returned to the administrator."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass
class _RawRow:
    row_number: int
    raw: dict[str, Any]
    pre_errors: list[str] = field(default_factory=list)


def _normalise_text(value: str) -> str:
    return " ".join(value.split()).casefold()


def _facility_key(name: str, district: str, state: str, city: str) -> tuple[str, str, str, str]:
    return (
        _normalise_text(name),
        _normalise_text(district),
        _normalise_text(state),
        _normalise_text(city),
    )


def _source_url_key(value: str | None) -> str | None:
    if not value:
        return None
    return value.rstrip("/").casefold()


def _clean_optional(value: Any, limit: int, field_name: str) -> tuple[str | None, str | None]:
    if value is None:
        return None, None
    cleaned = str(value).strip()
    if not cleaned:
        return None, None
    if len(cleaned) > limit:
        return None, f"{field_name} must be at most {limit} characters"
    return cleaned, None


def _clean_url(value: Any, field_name: str) -> tuple[str | None, str | None]:
    text, error = _clean_optional(value, MAX_URL_LENGTH, field_name)
    if error or text is None:
        return text, error
    parsed = urlparse(text)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None, f"{field_name} must be a valid http(s) URL"
    return text, None


def _parse_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(str(value).strip())
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def _parse_capacity(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    cleaned = str(value).strip().replace(",", "")
    if not cleaned:
        return 0
    try:
        number = float(cleaned)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or not number.is_integer():
        return None
    integer = int(number)
    if integer < 0 or integer > 1_000_000:
        return None
    return integer


def _detect_format(filename: str) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix == ".csv":
        return "csv"
    if suffix == ".json":
        return "json"
    raise ImportRequestError("Only .csv and .json files are supported")


def _parse_csv(content: bytes) -> list[_RawRow]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ImportRequestError("CSV files must be UTF-8 encoded") from exc
    if not text.strip():
        raise ImportRequestError("The uploaded file is empty")

    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        raise ImportRequestError("The CSV file has no header row")
    headers = [header.strip() for header in reader.fieldnames]
    if any(not header for header in headers):
        raise ImportRequestError("The CSV header contains an empty column name")
    if len(set(headers)) != len(headers):
        raise ImportRequestError("The CSV header contains duplicate column names")
    missing = [column for column in REQUIRED_FIELDS if column not in headers]
    if missing:
        raise ImportRequestError(
            f"Missing required column(s): {', '.join(missing)}"
        )
    reader.fieldnames = headers

    rows: list[_RawRow] = []
    for row_number, raw in enumerate(reader, start=2):
        cleaned = {
            (key or "").strip(): value
            for key, value in raw.items()
            if key is not None
        }
        if all(value is None or str(value).strip() == "" for value in cleaned.values()):
            continue
        rows.append(_RawRow(row_number=row_number, raw=cleaned))
    return rows


def _parse_json(content: bytes) -> list[_RawRow]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ImportRequestError("JSON files must be UTF-8 encoded") from exc
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ImportRequestError(f"Invalid JSON: {exc.msg}") from exc

    if isinstance(payload, dict):
        items = payload.get("facilities")
        if not isinstance(items, list):
            raise ImportRequestError(
                "JSON must be a list of facilities or an object with a 'facilities' list"
            )
    elif isinstance(payload, list):
        items = payload
    else:
        raise ImportRequestError(
            "JSON must be a list of facilities or an object with a 'facilities' list"
        )

    rows: list[_RawRow] = []
    for index, item in enumerate(items, start=1):
        if isinstance(item, dict):
            rows.append(_RawRow(row_number=index, raw=item))
        else:
            rows.append(
                _RawRow(
                    row_number=index,
                    raw={},
                    pre_errors=["Each JSON facility entry must be an object"],
                )
            )
    return rows


def _validate_row(
    raw_row: _RawRow,
    batch_data_origin: str,
    batch_source_name: str | None,
    batch_source_url: str | None,
) -> tuple[dict[str, Any] | None, list[str], bool]:
    errors = list(raw_row.pre_errors)
    raw = raw_row.raw

    def required_text(field_name: str, minimum: int, maximum: int) -> str | None:
        value = raw.get(field_name)
        if value is None or not str(value).strip():
            errors.append(f"{field_name} is required")
            return None
        cleaned = str(value).strip()
        if len(cleaned) < minimum:
            errors.append(f"{field_name} must be at least {minimum} characters")
            return None
        if len(cleaned) > maximum:
            errors.append(f"{field_name} must be at most {maximum} characters")
            return None
        return cleaned

    facility_name = required_text("facility_name", 2, 200)
    state = required_text("state", 2, 80)
    district = required_text("district", 2, 120)
    city = required_text("city", 2, 120)

    facility_type_raw = raw.get("facility_type")
    facility_type = None
    if facility_type_raw is None or not str(facility_type_raw).strip():
        errors.append("facility_type is required")
    else:
        candidate = str(facility_type_raw).strip()
        by_name = {category.casefold(): category for category in FACILITY_TYPES}
        facility_type = by_name.get(candidate.casefold())
        if facility_type is None:
            errors.append(
                f"facility_type '{candidate}' is not supported. Allowed values: "
                + ", ".join(FACILITY_TYPES)
            )

    address, address_error = _clean_optional(raw.get("address"), 300, "address")
    if address_error:
        errors.append(address_error)

    locality, locality_error = _clean_optional(raw.get("locality"), 120, "locality")
    if locality_error:
        errors.append(locality_error)
    postal_code, postal_error = _clean_optional(raw.get("postal_code"), 12, "postal_code")
    if postal_error:
        errors.append(postal_error)
    if postal_code and not PIN_PATTERN.match(postal_code):
        errors.append(
            "postal_code must be a 6-digit Indian PIN supplied by the source"
        )

    operating_hours, hours_error = _clean_optional(
        raw.get("operating_hours"), 80, "operating_hours"
    )
    if hours_error:
        errors.append(hours_error)
    operating_hours = operating_hours or "24x7"

    latitude = _parse_float(raw.get("latitude"))
    if latitude is None:
        errors.append("latitude must be a number")
    elif latitude < -90 or latitude > 90:
        errors.append("latitude must be between -90 and 90")

    longitude = _parse_float(raw.get("longitude"))
    if longitude is None:
        errors.append("longitude must be a number")
    elif longitude < -180 or longitude > 180:
        errors.append("longitude must be between -180 and 180")

    capacity_value = raw.get("total_capacity")
    if capacity_value is None or (
        isinstance(capacity_value, str) and not capacity_value.strip()
    ):
        total_capacity = 0
    else:
        total_capacity = _parse_capacity(capacity_value)
        if total_capacity is None:
            errors.append("total_capacity must be an integer between 0 and 1000000")
            total_capacity = 0

    row_source_name, source_error = _clean_optional(raw.get("source_name"), 200, "source_name")
    if source_error:
        errors.append(source_error)
    source_name = row_source_name or batch_source_name
    if not source_name:
        errors.append(
            "source_name is required to preserve provenance (provide it in the file or import form)"
        )

    row_source_url, url_error = _clean_url(raw.get("source_url"), "source_url")
    if url_error:
        errors.append(url_error)
    source_url = row_source_url or batch_source_url
    if source_url:
        checked_url, checked_error = _clean_url(source_url, "source_url")
        if checked_error:
            errors.append(checked_error)
            source_url = None
        else:
            source_url = checked_url

    if errors:
        return None, errors, bool(row_source_url)

    return (
        {
            "facility_name": facility_name,
            "facility_type": facility_type,
            "state": state,
            "district": district,
            "city": city,
            "locality": locality,
            "postal_code": postal_code,
            "address": address or "",
            "latitude": latitude,
            "longitude": longitude,
            "operating_hours": operating_hours,
            "total_capacity": total_capacity,
            "source_name": source_name,
            "source_url": source_url,
            "data_origin": batch_data_origin,
        },
        [],
        bool(row_source_url),
    )


def _evaluate_rows(
    db: Session,
    rows: list[_RawRow],
    data_origin: str,
    source_name: str | None,
    source_url: str | None,
) -> list[dict[str, Any]]:
    existing_by_key: dict[tuple[str, str, str, str], tuple[int, str]] = {}
    existing_by_url: dict[str, tuple[int, str]] = {}
    for facility_id, facility_name, district, state, city, existing_url in db.query(
        Facility.id,
        Facility.facility_name,
        Facility.district,
        Facility.state,
        Facility.city,
        Facility.source_url,
    ):
        existing_by_key.setdefault(
            _facility_key(facility_name, district, state, city),
            (facility_id, facility_name),
        )
        url_key = _source_url_key(existing_url)
        if url_key:
            existing_by_url.setdefault(url_key, (facility_id, facility_name))

    seen_keys: dict[tuple[str, str, str, str], int] = {}
    seen_urls: dict[str, int] = {}
    results: list[dict[str, Any]] = []

    for raw_row in rows:
        values, errors, row_level_source_url = _validate_row(
            raw_row, data_origin, source_name, source_url
        )
        if errors or values is None:
            results.append(
                {
                    "row_number": raw_row.row_number,
                    "status": "error",
                    "errors": errors,
                    "duplicate_of": None,
                    "duplicate_of_name": None,
                    "duplicate_reason": None,
                    "values": None,
                }
            )
            continue

        key = _facility_key(
            values["facility_name"],
            values["district"],
            values["state"],
            values["city"],
        )
        # A dataset-level source URL is shared by every row, so only a URL supplied
        # per row can identify an individual duplicate facility.
        url_key = _source_url_key(values["source_url"]) if row_level_source_url else None

        duplicate_of = None
        duplicate_name = None
        duplicate_reason = None
        if key in existing_by_key:
            duplicate_of, duplicate_name = existing_by_key[key]
            duplicate_reason = "existing_facility"
        elif url_key and url_key in existing_by_url:
            duplicate_of, duplicate_name = existing_by_url[url_key]
            duplicate_reason = "source_url"
        elif key in seen_keys:
            duplicate_name = f"row {seen_keys[key]} in this file"
            duplicate_reason = "within_file"
        elif url_key and url_key in seen_urls:
            duplicate_name = f"row {seen_urls[url_key]} in this file"
            duplicate_reason = "within_file_source_url"

        if duplicate_reason:
            results.append(
                {
                    "row_number": raw_row.row_number,
                    "status": "duplicate",
                    "errors": [],
                    "duplicate_of": duplicate_of,
                    "duplicate_of_name": duplicate_name,
                    "duplicate_reason": duplicate_reason,
                    "values": values,
                }
            )
            continue

        seen_keys[key] = raw_row.row_number
        if url_key:
            seen_urls[url_key] = raw_row.row_number
        results.append(
            {
                "row_number": raw_row.row_number,
                "status": "valid",
                "errors": [],
                "duplicate_of": None,
                "duplicate_of_name": None,
                "duplicate_reason": None,
                "values": values,
            }
        )

    return results


def _summarise(rows: list[dict[str, Any]]) -> dict[str, int]:
    return {
        "total": len(rows),
        "accepted": sum(1 for row in rows if row["status"] == "valid"),
        "rejected": sum(1 for row in rows if row["status"] == "error"),
        "duplicates": sum(1 for row in rows if row["status"] == "duplicate"),
    }


def _prepare(
    db: Session,
    filename: str,
    content: bytes,
    data_origin: str,
    source_name: str | None,
    source_url: str | None,
) -> tuple[str, str, list[dict[str, Any]]]:
    if len(content) > MAX_IMPORT_BYTES:
        raise ImportRequestError("File exceeds the 5 MB import limit", status_code=413)
    if not content:
        raise ImportRequestError("The uploaded file is empty")
    if data_origin not in DATA_ORIGINS:
        raise ImportRequestError(
            f"data_origin must be one of: {', '.join(DATA_ORIGINS)}"
        )

    cleaned_source_name, source_name_error = _clean_optional(source_name, 200, "source_name")
    if source_name_error:
        raise ImportRequestError(source_name_error)
    cleaned_source_url, source_url_error = _clean_url(source_url, "source_url")
    if source_url_error:
        raise ImportRequestError(source_url_error)

    safe_filename = Path(filename or "upload").name
    file_format = _detect_format(safe_filename)
    parsed = _parse_csv(content) if file_format == "csv" else _parse_json(content)
    if not parsed:
        raise ImportRequestError("The file contains no data rows")
    if len(parsed) > MAX_IMPORT_ROWS:
        raise ImportRequestError(
            f"File contains {len(parsed)} rows; the limit is {MAX_IMPORT_ROWS}",
            status_code=413,
        )

    rows = _evaluate_rows(
        db, parsed, data_origin, cleaned_source_name, cleaned_source_url
    )
    return safe_filename, file_format, rows


def preview_facilities(
    db: Session,
    *,
    filename: str,
    content: bytes,
    data_origin: str = "other",
    source_name: str | None = None,
    source_url: str | None = None,
) -> dict[str, Any]:
    safe_filename, file_format, rows = _prepare(
        db, filename, content, data_origin, source_name, source_url
    )
    return {
        "filename": safe_filename,
        "format": file_format,
        "source_name": source_name.strip() if source_name and source_name.strip() else None,
        "source_url": source_url.strip() if source_url and source_url.strip() else None,
        "data_origin": data_origin,
        "summary": _summarise(rows),
        "rows": rows,
    }


def commit_facilities(
    db: Session,
    *,
    filename: str,
    content: bytes,
    data_origin: str = "other",
    source_name: str | None = None,
    source_url: str | None = None,
) -> dict[str, Any]:
    safe_filename, file_format, rows = _prepare(
        db, filename, content, data_origin, source_name, source_url
    )

    created: list[Facility] = []
    for row in rows:
        if row["status"] != "valid" or row["values"] is None:
            continue
        values = row["values"]
        facility = Facility(
            facility_name=values["facility_name"],
            facility_type=values["facility_type"],
            state=values["state"],
            district=values["district"],
            city=values["city"],
            locality=values.get("locality"),
            postal_code=values.get("postal_code"),
            address=values["address"],
            latitude=values["latitude"],
            longitude=values["longitude"],
            operating_hours=values["operating_hours"],
            total_capacity=values["total_capacity"],
            source_name=values["source_name"],
            source_url=values["source_url"],
            data_origin=data_origin,
            verification_status="unverified",
        )
        db.add(facility)
        created.append(facility)

    db.commit()
    for facility in created:
        db.refresh(facility)

    issues = [
        {
            "row_number": row["row_number"],
            "status": "duplicate" if row["status"] == "duplicate" else "rejected",
            "errors": row["errors"],
            "duplicate_of": row["duplicate_of"],
            "duplicate_of_name": row["duplicate_of_name"],
            "duplicate_reason": row["duplicate_reason"],
            "facility_name": row["values"]["facility_name"] if row["values"] else None,
        }
        for row in rows
        if row["status"] != "valid"
    ]

    return {
        "filename": safe_filename,
        "format": file_format,
        "source_name": source_name.strip() if source_name and source_name.strip() else None,
        "source_url": source_url.strip() if source_url and source_url.strip() else None,
        "data_origin": data_origin,
        "summary": _summarise(rows),
        "created_ids": [facility.id for facility in created],
        "issues": issues,
    }
