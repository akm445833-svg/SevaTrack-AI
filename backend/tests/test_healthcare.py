"""Healthcare module: profiles, doctors, OPD schedules and honest labels."""
from __future__ import annotations

from app.core.constants import OFFICIAL_OPD_DISCLAIMER


def _specialization(client, headers, name="Cardiology") -> int:
    response = client.post(
        "/api/v1/admin/healthcare/specializations",
        json={"name": name, "description": "Heart care"},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_hospital_profile_and_doctor_workflow(client, seeded, admin_headers):
    facility_id = seeded["facility"].id
    created = client.post(
        "/api/v1/admin/healthcare/hospitals",
        json={
            "facility_id": facility_id,
            "hospital_type": "government",
            "description": "District hospital",
            "beds_total": 300,
            "emergency_services": True,
        },
        headers=admin_headers,
    )
    assert created.status_code == 201, created.text
    hospital = created.json()
    assert hospital["verification_status"] == "unverified"
    assert hospital["beds_total"] == 300
    assert hospital["data_origin"] == "synthetic_demo"

    specialization_id = _specialization(client, admin_headers)
    doctor = client.post(
        "/api/v1/admin/healthcare/doctors",
        json={
            "full_name": "Dr Asha Rao",
            "specialization_id": specialization_id,
            "registration_number": "MCI-12345",
            "qualifications": "MBBS, MD",
        },
        headers=admin_headers,
    )
    assert doctor.status_code == 201, doctor.text
    assert doctor.json()["verification_status"] == "unverified"

    affiliation = client.post(
        f"/api/v1/admin/healthcare/doctors/{doctor.json()['id']}/affiliations",
        json={"hospital_id": hospital["id"], "role": "Consultant", "is_primary": True},
        headers=admin_headers,
    )
    assert affiliation.status_code == 200, affiliation.text
    assert affiliation.json()["affiliations"][0]["hospital_name"] == "Pune Test General Hospital"

    schedule = client.post(
        "/api/v1/admin/healthcare/opd-schedules",
        json={
            "doctor_id": doctor.json()["id"],
            "hospital_id": hospital["id"],
            "day_of_week": 0,
            "start_time": "09:00",
            "end_time": "12:00",
            "room": "OPD 4",
        },
        headers=admin_headers,
    )
    assert schedule.status_code == 201, schedule.text
    assert schedule.json()["day_name"] == "Monday"

    meta = client.get("/api/v1/healthcare/meta")
    assert meta.status_code == 200
    assert meta.json()["opd_disclaimer"] == OFFICIAL_OPD_DISCLAIMER
    assert meta.json()["total_hospitals"] == 1
    assert meta.json()["total_doctors"] == 1

    public = client.get("/api/v1/healthcare/hospitals")
    assert public.status_code == 200
    item = public.json()["items"][0]
    assert item["doctors"][0]["doctor_name"] == "Dr Asha Rao"
    assert item["opd_schedules"][0]["source_url"] is None
    # Published timetable, never presented as live availability.
    assert "available" not in item or item.get("beds_available") is None


def test_doctor_verification_is_explicit(client, seeded, admin_headers):
    specialization_id = _specialization(client, admin_headers, "Orthopaedics")
    created = client.post(
        "/api/v1/admin/healthcare/doctors",
        json={"full_name": "Dr Vikram Shah", "specialization_id": specialization_id},
        headers=admin_headers,
    )
    doctor_id = created.json()["id"]
    verified = client.post(
        f"/api/v1/admin/healthcare/doctors/{doctor_id}/verification",
        json={"action": "verify", "note": "Checked state medical council register"},
        headers=admin_headers,
    )
    assert verified.status_code == 200
    assert verified.json()["verification_status"] == "verified"
    assert verified.json()["last_verified_at"] is not None

    listed = client.get(
        "/api/v1/healthcare/doctors", params={"verification_status": "verified"}
    )
    assert listed.json()["total"] == 1


def test_doctor_import_preview_and_commit(client, seeded, admin_headers):
    _specialization(client, admin_headers, "Paediatrics")
    csv_body = (
        "full_name,specialization,qualifications,experience_years\n"
        "Dr Meera Iyer,Paediatrics,MBBS DCH,12\n"
        "Dr Missing Specialisation,Cardiac Surgery,MBBS,4\n"
    ).encode()
    preview = client.post(
        "/api/v1/admin/healthcare/doctors/import/preview",
        files={"file": ("doctors.csv", csv_body, "text/csv")},
        headers=admin_headers,
    )
    assert preview.status_code == 200, preview.text
    assert preview.json()["summary"]["accepted"] == 1
    assert preview.json()["summary"]["rejected"] == 1

    commit = client.post(
        "/api/v1/admin/healthcare/doctors/import",
        files={"file": ("doctors.csv", csv_body, "text/csv")},
        headers=admin_headers,
    )
    assert commit.status_code == 201, commit.text
    assert commit.json()["summary"]["accepted"] == 1
    assert len(commit.json()["created_ids"]) == 1

    doctors = client.get("/api/v1/healthcare/doctors", params={"search": "Meera"})
    assert doctors.json()["total"] == 1
    assert doctors.json()["items"][0]["data_origin"] == "admin"


def test_global_search_includes_healthcare(client, seeded, admin_headers):
    facility_id = seeded["facility"].id
    client.post(
        "/api/v1/admin/healthcare/hospitals",
        json={"facility_id": facility_id, "hospital_type": "government"},
        headers=admin_headers,
    )
    response = client.get("/api/v1/facilities/search/all", params={"q": "Pune Test"})
    assert response.status_code == 200, response.text
    kinds = {group["kind"] for group in response.json()["groups"]}
    assert "facility" in kinds
    assert "hospital" in kinds
