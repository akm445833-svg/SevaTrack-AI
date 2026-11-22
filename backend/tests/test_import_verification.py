"""Bulk import, provenance preservation and administrator verification tests."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import Facility, FacilityVerificationEvent, OperationalRecord
from tests.conftest import auth_header

CSV_HEADER = (
    "facility_name,facility_type,state,district,city,address,latitude,longitude,"
    "operating_hours,total_capacity,source_name,source_url\n"
)


def _csv(*rows: str) -> bytes:
    return (CSV_HEADER + "".join(rows)).encode("utf-8")


def _post_import(
    client,
    headers,
    content: bytes,
    *,
    filename: str = "facilities.csv",
    commit: bool = False,
    data_origin: str = "official",
    source_name: str | None = "Municipal Registry",
    source_url: str | None = "https://data.example.gov.in/facilities",
):
    url = "/api/v1/admin/facilities/import" if commit else "/api/v1/admin/facilities/import/preview"
    data = {"data_origin": data_origin}
    if source_name is not None:
        data["source_name"] = source_name
    if source_url is not None:
        data["source_url"] = source_url
    media_type = "application/json" if filename.endswith(".json") else "text/csv"
    return client.post(
        url,
        files={"file": (filename, content, media_type)},
        data=data,
        headers=headers,
    )


def _facility_payload(name: str = "Admin Entered Clinic") -> dict:
    return {
        "facility_name": name,
        "facility_type": "Government Clinic",
        "state": "Kerala",
        "district": "Ernakulam",
        "city": "Kochi",
        "address": "MG Road, Kochi",
        "latitude": 9.9312,
        "longitude": 76.2673,
        "operating_hours": "08:00-20:00",
        "total_capacity": 60,
    }


def test_csv_preview_and_commit_preserve_provenance(client, seeded, admin_headers):
    content = _csv(
        "Imported Rural Clinic,Government Clinic,Kerala,Ernakulam,Kochi,Main Road,"
        "9.9312,76.2673,08:00-20:00,60,,\n",
        "Imported Water Point,Drinking Water Facility,Kerala,Ernakulam,Kochi,Market Road,"
        "9.9400,76.2700,,,\n",
    )

    preview = _post_import(client, admin_headers, content)
    assert preview.status_code == 200
    body = preview.json()
    assert body["format"] == "csv"
    assert body["data_origin"] == "official"
    assert body["summary"] == {"total": 2, "accepted": 2, "rejected": 0, "duplicates": 0}
    assert body["rows"][0]["status"] == "valid"
    assert body["rows"][0]["values"]["source_name"] == "Municipal Registry"
    assert body["rows"][0]["values"]["source_url"] == "https://data.example.gov.in/facilities"
    assert body["rows"][1]["values"]["operating_hours"] == "24x7"
    assert body["rows"][1]["values"]["total_capacity"] == 0

    commit = _post_import(client, admin_headers, content, commit=True)
    assert commit.status_code == 200
    result = commit.json()
    assert result["summary"]["accepted"] == 2
    assert len(result["created_ids"]) == 2
    assert result["issues"] == []

    detail = client.get(f"/api/v1/facilities/{result['created_ids'][0]}").json()
    assert detail["verification_status"] == "unverified"
    assert detail["data_origin"] == "official"
    assert detail["source_name"] == "Municipal Registry"
    assert detail["source_url"] == "https://data.example.gov.in/facilities"
    assert detail["verified_by"] is None
    assert detail["verification_history"] == []


def test_csv_row_validation_and_file_level_errors(client, seeded, admin_headers):
    content = _csv(
        "Bad Latitude,Government Clinic,Kerala,Ernakulam,Kochi,Road,200,76.2,,,\n",
        "Unknown Category,Space Station,Kerala,Ernakulam,Kochi,Road,9.9,76.2,,,\n",
        ",Government Clinic,Kerala,Ernakulam,Kochi,Road,9.9,76.2,,,\n",
    )
    preview = _post_import(client, admin_headers, content)
    assert preview.status_code == 200
    summary = preview.json()["summary"]
    assert summary == {"total": 3, "accepted": 0, "rejected": 3, "duplicates": 0}
    errors = " ".join(
        error for row in preview.json()["rows"] for error in row["errors"]
    )
    assert "latitude must be between" in errors
    assert "is not supported" in errors
    assert "facility_name is required" in errors

    missing_column = _csv("Only Name,Government Clinic,Kerala,Ernakulam,Kochi,Road,9.9,76.2,,,\n")
    missing_column = missing_column.replace(b"longitude,", b"")
    response = _post_import(client, admin_headers, missing_column)
    assert response.status_code == 400
    assert "Missing required column" in response.json()["detail"]

    wrong_format = _post_import(
        client, admin_headers, b"whatever", filename="facilities.xlsx"
    )
    assert wrong_format.status_code == 400
    assert "Only .csv and .json" in wrong_format.json()["detail"]

    empty = _post_import(client, admin_headers, b"")
    assert empty.status_code == 400
    assert "empty" in empty.json()["detail"]

    no_source = _post_import(
        client,
        admin_headers,
        _csv("No Source Clinic,Government Clinic,Kerala,Ernakulam,Kochi,Road,9.9,76.2,,,\n"),
        source_name=None,
        source_url=None,
    )
    assert no_source.status_code == 200
    row = no_source.json()["rows"][0]
    assert row["status"] == "error"
    assert any("source_name is required" in error for error in row["errors"])


def test_json_duplicate_detection_against_db_and_within_file(client, seeded, admin_headers):
    payload = [
        {
            "facility_name": "Pune Test General Hospital",
            "facility_type": "Government Hospital",
            "state": "Maharashtra",
            "district": "Pune",
            "city": "Pune",
            "latitude": 18.52,
            "longitude": 73.85,
        },
        {
            "facility_name": "JSON Community Clinic",
            "facility_type": "government clinic",
            "state": "Kerala",
            "district": "Ernakulam",
            "city": "Kochi",
            "latitude": 9.93,
            "longitude": 76.26,
        },
        {
            "facility_name": "  json community   clinic ",
            "facility_type": "Government Clinic",
            "state": "Kerala",
            "district": "Ernakulam",
            "city": "Kochi",
            "latitude": 9.93,
            "longitude": 76.26,
        },
        {
            "facility_name": "Broken Coordinates",
            "facility_type": "Government Clinic",
            "state": "Kerala",
            "district": "Ernakulam",
            "city": "Kochi",
            "latitude": "not-a-number",
            "longitude": 76.26,
        },
    ]
    content = json.dumps(payload).encode("utf-8")

    preview = _post_import(client, admin_headers, content, filename="facilities.json")
    assert preview.status_code == 200
    body = preview.json()
    assert body["format"] == "json"
    assert body["summary"] == {"total": 4, "accepted": 1, "rejected": 1, "duplicates": 2}
    assert body["rows"][0]["duplicate_reason"] == "existing_facility"
    assert body["rows"][0]["duplicate_of"] == seeded["facility"].id
    assert body["rows"][2]["duplicate_reason"] == "within_file"
    assert body["rows"][2]["duplicate_of"] is None

    commit = _post_import(client, admin_headers, content, filename="facilities.json", commit=True)
    assert commit.status_code == 200
    result = commit.json()
    assert result["summary"]["accepted"] == 1
    assert len(result["created_ids"]) == 1
    assert len(result["issues"]) == 3
    assert result["issues"][0]["duplicate_of_name"] == "Pune Test General Hospital"

    original = client.get(f"/api/v1/facilities/{seeded['facility'].id}").json()
    assert original["facility_name"] == "Pune Test General Hospital"
    assert original["data_origin"] == "synthetic_demo"
    assert original["verification_status"] == "unverified"

    again = _post_import(client, admin_headers, content, filename="facilities.json")
    assert again.json()["summary"] == {
        "total": 4,
        "accepted": 0,
        "rejected": 1,
        "duplicates": 3,
    }


def test_import_request_validation_errors(client, seeded, admin_headers):
    content = _csv("Validation Clinic,Government Clinic,Kerala,Ernakulam,Kochi,Road,9.9,76.2,,,\n")

    bad_origin = _post_import(
        client, admin_headers, content, data_origin="not-a-real-origin"
    )
    assert bad_origin.status_code == 400
    assert "data_origin must be one of" in bad_origin.json()["detail"]

    bad_url = _post_import(
        client, admin_headers, content, source_url="ftp://files.example.gov.in/data.csv"
    )
    assert bad_url.status_code == 400
    assert "valid http(s) URL" in bad_url.json()["detail"]

    invalid_json = _post_import(
        client, admin_headers, b"{not valid json", filename="facilities.json"
    )
    assert invalid_json.status_code == 400
    assert "Invalid JSON" in invalid_json.json()["detail"]

    wrong_json_shape = _post_import(
        client, admin_headers, b'{"rows": []}', filename="facilities.json"
    )
    assert wrong_json_shape.status_code == 400
    assert "facilities" in wrong_json_shape.json()["detail"]

    oversized = _post_import(client, admin_headers, b"a" * (5 * 1024 * 1024 + 1))
    assert oversized.status_code == 413


def test_import_requires_administrator(client, seeded, citizen_headers):
    content = _csv("Permission Clinic,Government Clinic,Kerala,Ernakulam,Kochi,Road,9.9,76.2,,,\n")
    assert client.post(
        "/api/v1/admin/facilities/import/preview",
        files={"file": ("facilities.csv", content, "text/csv")},
        data={"data_origin": "official", "source_name": "Registry"},
    ).status_code == 401
    assert _post_import(client, citizen_headers, content).status_code == 403
    assert _post_import(client, citizen_headers, content, commit=True).status_code == 403


def test_import_does_not_overwrite_verified_facility(
    client, seeded, admin_headers, db
):
    created = client.post(
        "/api/v1/facilities", json=_facility_payload(), headers=admin_headers
    )
    assert created.status_code == 201
    facility_id = created.json()["id"]

    verified = client.post(
        f"/api/v1/admin/facilities/{facility_id}/verification",
        json={"action": "verify", "note": "Checked against registry"},
        headers=admin_headers,
    )
    assert verified.status_code == 201

    content = _csv(
        "Admin Entered Clinic,Government Clinic,Kerala,Ernakulam,Kochi,"
        "Different Road,9.95,76.28,24x7,10,,\n"
    )
    commit = _post_import(client, admin_headers, content, commit=True)
    assert commit.status_code == 200
    result = commit.json()
    assert result["summary"]["accepted"] == 0
    assert result["summary"]["duplicates"] == 1
    assert result["created_ids"] == []

    detail = client.get(f"/api/v1/facilities/{facility_id}").json()
    assert detail["verification_status"] == "verified"
    assert detail["data_origin"] == "admin"
    assert detail["source_name"] == "Administrator entry"
    assert detail["address"] == "MG Road, Kochi"


def test_verification_workflow_permissions_and_history(
    client, seeded, admin_headers, citizen_headers
):
    created = client.post(
        "/api/v1/facilities", json=_facility_payload(), headers=admin_headers
    )
    facility_id = created.json()["id"]
    assert created.json()["verification_status"] == "unverified"
    assert created.json()["data_origin"] == "admin"

    endpoint = f"/api/v1/admin/facilities/{facility_id}/verification"
    assert client.post(endpoint, json={"action": "verify"}).status_code == 401
    assert client.post(
        endpoint, json={"action": "verify"}, headers=citizen_headers
    ).status_code == 403
    assert client.post(
        endpoint, json={"action": "reject"}, headers=admin_headers
    ).status_code == 422

    verified = client.post(
        endpoint,
        json={"action": "verify", "note": "Validated against municipal records"},
        headers=admin_headers,
    )
    assert verified.status_code == 201
    payload = verified.json()
    assert payload["verification_status"] == "verified"
    assert payload["verified_by"] == seeded["admin"].id
    assert payload["verifier_name"] == "Test Admin"
    assert payload["verified_at"] is not None
    assert payload["last_verified_at"] is not None
    assert payload["event"]["action"] == "verified"
    assert payload["event"]["previous_status"] == "unverified"

    rejected = client.post(
        endpoint,
        json={"action": "reject", "note": "Coordinates point to a closed site"},
        headers=admin_headers,
    )
    assert rejected.status_code == 201
    payload = rejected.json()
    assert payload["verification_status"] == "rejected"
    assert payload["verified_by"] is None
    assert payload["verified_at"] is None
    assert payload["last_verified_at"] is not None
    assert payload["event"]["previous_status"] == "verified"

    history = client.get(
        f"/api/v1/admin/facilities/{facility_id}/verification-history",
        headers=admin_headers,
    )
    assert history.status_code == 200
    events = history.json()
    assert len(events) == 2
    assert events[0]["action"] == "rejected"
    assert events[1]["action"] == "verified"
    assert events[0]["admin_id"] == seeded["admin"].id
    assert events[0]["admin_name"] == "Test Admin"

    public_detail = client.get(f"/api/v1/facilities/{facility_id}").json()
    assert public_detail["verification_status"] == "rejected"
    assert len(public_detail["verification_history"]) == 2

    queue = client.get(
        "/api/v1/admin/facilities/review?verification_status=rejected",
        headers=admin_headers,
    )
    assert queue.status_code == 200
    assert any(item["id"] == facility_id for item in queue.json()["items"])

    stats = client.get("/api/v1/data/statistics").json()
    assert stats["verification_counts"]["rejected"] == 1


def test_synthetic_facilities_cannot_be_verified(client, seeded, admin_headers, db):
    response = client.post(
        f"/api/v1/admin/facilities/{seeded['facility'].id}/verification",
        json={"action": "verify", "note": "Attempt to verify demo data"},
        headers=admin_headers,
    )
    assert response.status_code == 409
    assert "Synthetic demonstration facilities" in response.json()["detail"]

    db.expire_all()
    facility = db.get(Facility, seeded["facility"].id)
    assert facility.verification_status == "unverified"
    assert facility.verified_by is None
    assert db.query(FacilityVerificationEvent).count() == 0

    queue = client.get(
        "/api/v1/admin/facilities/review?verification_status=unverified",
        headers=admin_headers,
    )
    assert queue.status_code == 200
    assert all(item["data_origin"] != "synthetic_demo" for item in queue.json()["items"])


def test_verification_endpoints_require_admin(client, seeded, citizen_headers):
    facility_id = seeded["facility"].id
    assert client.get(
        f"/api/v1/admin/facilities/{facility_id}/verification-history"
    ).status_code == 401
    assert client.get(
        "/api/v1/admin/facilities/review", headers=citizen_headers
    ).status_code == 403
    assert client.post(
        f"/api/v1/admin/facilities/{facility_id}/verification",
        json={"action": "verify"},
        headers=citizen_headers,
    ).status_code == 403
    assert client.get(
        f"/api/v1/admin/facilities/999999/verification-history",
        headers=citizen_headers,
    ).status_code == 403


def test_verification_history_missing_facility(client, seeded, admin_headers):
    response = client.get(
        "/api/v1/admin/facilities/999999/verification-history", headers=admin_headers
    )
    assert response.status_code == 404


def test_public_provenance_filters_and_meta(client, seeded):
    synthetic = client.get(
        "/api/v1/facilities?data_origin=synthetic_demo&verification_status=unverified"
    ).json()
    assert synthetic["total"] == 1
    assert synthetic["items"][0]["id"] == seeded["facility"].id
    assert synthetic["items"][0]["source_name"].startswith("SevaTrack synthetic")

    official = client.get("/api/v1/facilities?data_origin=official").json()
    assert official["total"] == 1
    assert official["items"][0]["id"] == seeded["empty_facility"].id

    rejected = client.get("/api/v1/facilities?verification_status=rejected").json()
    assert rejected["total"] == 0

    bad_status = client.get("/api/v1/facilities?verification_status=approved")
    assert bad_status.status_code == 422

    meta = client.get("/api/v1/facilities/meta/filters").json()
    assert meta["total"] == 2
    status_counts = {item["status"]: item["count"] for item in meta["verification_statuses"]}
    assert status_counts["unverified"] == 2
    origin_counts = {item["origin"]: item["count"] for item in meta["data_origins"]}
    assert origin_counts["synthetic_demo"] == 1
    assert origin_counts["official"] == 1


def test_operational_record_unique_constraint(db, seeded):
    facility_id = seeded["facility"].id
    recorded_at = datetime.combine(date.today() - timedelta(days=60), datetime.min.time())
    for _ in range(2):
        db.add(
            OperationalRecord(
                facility_id=facility_id,
                recorded_at=recorded_at,
                operational_status="operational",
                uptime_hours=24.0,
                downtime_hours=0.0,
                utilization_rate=0.4,
                data_source="test",
                is_synthetic=False,
            )
        )
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()

    assert (
        db.query(OperationalRecord)
        .filter(
            OperationalRecord.facility_id == facility_id,
            OperationalRecord.recorded_at == recorded_at,
        )
        .count()
        == 0
    )
