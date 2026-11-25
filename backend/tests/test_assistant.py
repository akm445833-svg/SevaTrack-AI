"""Grounded Smart Citizen Assistant intent, access-control and honesty tests."""
from __future__ import annotations

import pytest

from app.core.config import settings
from app.core.constants import OFFICIAL_OPD_DISCLAIMER, SCHEDULE_DISCLAIMER
from app.models import (
    BusRoute,
    BusStop,
    CitizenComplaint,
    Doctor,
    DoctorAffiliation,
    Hospital,
    MedicalSpecialization,
    OPDSchedule,
    Prediction,
    RailwayStation,
    RouteStop,
    Train,
    TrainStop,
)
from tests.conftest import auth_header

PUNE_LOCATION = {"latitude": 18.5204, "longitude": 73.8567, "label": "Pune"}


def _query(client, message: str, *, headers=None, location=None, language="auto"):
    payload = {"message": message, "language": language}
    if location is not None:
        payload["location"] = location
    return client.post("/api/v1/assistant/query", json=payload, headers=headers or {})


def _seed_healthcare(db, seeded):
    hospital = Hospital(
        facility_id=seeded["facility"].id,
        hospital_type="government",
        beds_total=120,
    )
    specialization = MedicalSpecialization(name="Cardiology", description="Heart care")
    db.add_all([hospital, specialization])
    db.flush()
    doctor = Doctor(
        full_name="Dr Asha Rao",
        specialization_id=specialization.id,
        qualifications="MBBS, MD",
        experience_years=12,
        data_origin="official",
        source_url="https://registry.example.gov.in/doctors/asha-rao",
    )
    db.add(doctor)
    db.flush()
    db.add_all(
        [
            DoctorAffiliation(
                doctor_id=doctor.id,
                hospital_id=hospital.id,
                role="Consultant",
                is_primary=True,
            ),
            OPDSchedule(
                doctor_id=doctor.id,
                hospital_id=hospital.id,
                day_of_week=0,
                start_time="09:00",
                end_time="12:00",
            ),
        ]
    )
    db.commit()
    return hospital, doctor


def _seed_transport(db):
    stop = BusStop(
        name="Pune Central Stop",
        code="PUNE-STOP",
        latitude=18.5204,
        longitude=73.8567,
        source_url="https://transport.example.gov.in/stops/pune-central",
    )
    route = BusRoute(
        short_name="7",
        long_name="Hadapsar to Swargate",
        route_type="bus",
        source_url="https://transport.example.gov.in/routes/7",
    )
    station = RailwayStation(
        name="Pune & Central",
        code="PUNE",
        latitude=18.5286,
        longitude=73.8742,
        address="Station Road, Pune",
    )
    train = Train(
        train_number="11007",
        train_name="Deccan Express",
        source_url="https://railway.example.gov.in/trains/11007",
    )
    db.add_all([stop, route, station, train])
    db.flush()
    db.add_all(
        [
            RouteStop(route_id=route.id, stop_id=stop.id, stop_sequence=1),
            TrainStop(train_id=train.id, station_id=station.id, stop_sequence=1),
        ]
    )
    db.commit()
    return stop, route, station, train


def _create_complaint(db, seeded, *, citizen_id=None, reference="ST-20261124-ABC123"):
    complaint = CitizenComplaint(
        reference_id=reference,
        facility_id=seeded["facility"].id,
        citizen_id=citizen_id or seeded["citizen"].id,
        category="damaged",
        description="The main entrance ramp is broken and unsafe.",
        status="under_review",
        priority="high",
        assigned_admin_id=seeded["admin"].id,
    )
    db.add(complaint)
    db.commit()
    db.refresh(complaint)
    return complaint


def test_public_facility_answers_preserve_origin_and_verification(client, seeded):
    response = _query(client, "Show facilities in Pune")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["state"] == "answered"
    assert body["intent"] == "facility"
    cards = {card["title"]: card for card in body["cards"]}
    assert cards["Pune Test General Hospital"]["data_origin"] == "synthetic_demo"
    assert cards["Pune Test General Hospital"]["verification_status"] == "unverified"
    assert cards["Pune Empty Facility"]["data_origin"] == "official"
    assert cards["Pune Empty Facility"]["source_name"] == "Test Official Registry"
    assert cards["Pune Empty Facility"]["source_url"].startswith("https://")

    synthetic = _query(client, "Show synthetic demo facilities").json()
    assert [card["title"] for card in synthetic["cards"]] == ["Pune Test General Hospital"]


def test_nearby_queries_require_location_and_use_stored_coordinates(client, seeded):
    hindi = _query(client, "मेरे पास के अस्पताल दिखाओ")
    assert hindi.status_code == 200
    assert hindi.json()["language"] == "hi"
    assert hindi.json()["state"] == "needs_location"

    nearby = _query(client, "Show facilities near me", location=PUNE_LOCATION).json()
    assert nearby["state"] == "answered"
    assert nearby["cards"][0]["distance_km"] == 0.0
    assert nearby["cards"][0]["href"].startswith("/facilities/")

    unavailable = _query(
        client, "Show available facilities near me", location=PUNE_LOCATION
    ).json()
    assert unavailable["state"] == "answered"
    assert unavailable["cards"]


def test_prediction_answers_only_use_stored_model_snapshots(client, seeded):
    predicted = _query(
        client, "Show prediction for Pune Test General Hospital"
    ).json()
    assert predicted["state"] == "answered"
    assert predicted["intent"] == "prediction"
    assert "model estimate" in predicted["answer"].lower()
    prediction_card = next(
        card for card in predicted["cards"] if card["type"] == "prediction"
    )
    assert prediction_card["facts"]
    assert "live" in prediction_card["disclaimer"].lower()

    missing = _query(client, "Show prediction for Pune Empty Facility").json()
    assert missing["state"] == "answered"
    assert "no stored ml prediction" in missing["answer"].lower()


def test_hospital_doctor_specialisation_and_opd_answers(client, db, seeded):
    hospital, doctor = _seed_healthcare(db, seeded)

    cardiologist = _query(client, "Find a cardiologist").json()
    assert cardiologist["state"] == "answered"
    assert cardiologist["intent"] == "doctor"
    assert cardiologist["cards"][0]["title"] == "Dr Asha Rao"
    assert cardiologist["cards"][0]["verification_status"] == "unverified"
    assert cardiologist["disclaimer"] == OFFICIAL_OPD_DISCLAIMER
    opd = next(
        fact for fact in cardiologist["cards"][0]["facts"] if fact["label"] == "Published OPD"
    )
    assert "Monday 09:00–12:00" in opd["value"]

    hospitals = _query(client, "Show hospitals in Pune").json()
    assert hospitals["state"] == "answered"
    assert hospitals["cards"][0]["href"] == f"/healthcare?tab=hospitals&hospital={hospital.id}"

    nearby = _query(client, "Show doctors near me", location=PUNE_LOCATION).json()
    assert nearby["state"] == "answered"
    assert nearby["cards"][0]["id"] == f"doctor-{doctor.id}"


def test_transport_cards_keep_published_schedule_disclaimers(client, db, seeded):
    stop, route, station, train = _seed_transport(db)

    routes = _query(client, "Show bus routes").json()
    assert routes["state"] == "answered"
    assert routes["cards"][0]["href"] == f"/transport?tab=routes&route={route.id}"
    assert routes["disclaimer"] == SCHEDULE_DISCLAIMER

    stops = _query(client, "Find bus stops").json()
    assert stops["cards"][0]["href"] == f"/transport?tab=stops&stop={stop.id}"

    stations = _query(client, "Find railway stations").json()
    assert stations["intent"] == "station"
    assert stations["cards"][0]["href"] == (
        f"/transport?tab=stations&station={station.id}&q=Pune%20%26%20Central"
    )

    trains = _query(client, "Find train 11007").json()
    assert trains["intent"] == "train"
    assert trains["cards"][0]["href"] == f"/transport?tab=trains&train={train.id}"
    live_fact = next(
        fact for fact in trains["cards"][0]["facts"] if fact["label"] == "Live running status"
    )
    assert live_fact["value"] == "Unavailable"


def test_complaint_status_requires_authentication_and_owner_access(client, db, seeded):
    complaint = _create_complaint(db, seeded)
    message = f"Check complaint {complaint.reference_id}"

    anonymous = _query(client, message).json()
    assert anonymous["state"] == "needs_auth"
    assert anonymous["cards"] == []

    own = _query(client, message, headers=auth_header(seeded["citizen_token"])).json()
    assert own["state"] == "answered"
    assert own["cards"][0]["type"] == "complaint"
    assert own["cards"][0]["href"] == f"/complaints/{complaint.id}"
    serialised = str(own).casefold()
    assert "description" not in serialised
    assert "citizen_email" not in serialised
    assert "test admin" not in serialised

    other = _query(client, message, headers=auth_header(seeded["admin_token"])).json()
    missing = _query(
        client,
        "Check complaint ST-20261124-ZZZ999",
        headers=auth_header(seeded["citizen_token"]),
    ).json()
    assert other["state"] == missing["state"] == "no_results"
    assert other["answer"] == missing["answer"]
    assert other["cards"] == missing["cards"] == []

    no_reference = _query(
        client, "Check my complaint", headers=auth_header(seeded["citizen_token"])
    ).json()
    assert no_reference["state"] == "needs_reference"


def test_unknown_and_unsupported_queries_never_fabricate_results(client, seeded):
    unknown = _query(client, "Show facilities in Atlantis").json()
    assert unknown["state"] == "no_results"
    assert unknown["cards"] == []
    assert "does not invent" in unknown["disclaimer"].lower()

    unsupported = _query(client, "What is the weather tomorrow?").json()
    assert unsupported["state"] == "unsupported"
    assert unsupported["cards"] == []


@pytest.mark.parametrize(
    "payload",
    [
        {"message": "   "},
        {"message": "x" * 501},
        {"message": "Show facilities", "language": "fr"},
        {"message": "Show facilities", "location": {"latitude": 91, "longitude": 73}},
        {"message": "Show facilities", "location": {"latitude": 18, "longitude": 181}},
    ],
)
def test_assistant_request_validation(client, payload):
    response = client.post("/api/v1/assistant/query", json=payload)
    assert response.status_code == 422


def test_assistant_has_a_dedicated_rate_limit(client, seeded, monkeypatch):
    monkeypatch.setattr(settings, "assistant_rate_limit_per_minute", 2)
    first = _query(client, "Show facilities")
    second = _query(client, "Show facilities")
    blocked = _query(client, "Show facilities")
    assert first.status_code == second.status_code == 200
    assert first.headers["X-RateLimit-Limit"] == "2"
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) >= 1


def test_assistant_queries_do_not_write_predictions_or_complaints(client, db, seeded):
    before = (db.query(Prediction).count(), db.query(CitizenComplaint).count())
    response = _query(client, "Show prediction for Pune Test General Hospital")
    assert response.status_code == 200
    after = (db.query(Prediction).count(), db.query(CitizenComplaint).count())
    assert after == before
