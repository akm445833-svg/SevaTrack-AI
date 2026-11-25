"""Unified search across facilities, healthcare and transport."""
from __future__ import annotations

from sqlalchemy import case, or_
from sqlalchemy.orm import Session

from app.models import (
    BusRoute,
    BusStop,
    Doctor,
    Facility,
    Hospital,
    MedicalSpecialization,
    RailwayStation,
    Train,
)


def _match_reason(facility: Facility, needle: str) -> str:
    if needle in facility.facility_name.casefold():
        return "Name"
    if needle in facility.facility_type.casefold():
        return "Facility type"
    for value, label in (
        (facility.city, "City"),
        (facility.district, "District"),
        (facility.state, "State"),
    ):
        if needle in (value or "").casefold():
            return label
    return "Facility"


def search_facilities(db: Session, query: str, limit: int = 25) -> list[dict]:
    text = " ".join((query or "").split())
    if len(text) < 2:
        return []
    needle = text.casefold()
    like = f"%{text}%"
    filters = or_(
        Facility.facility_name.ilike(like),
        Facility.facility_type.ilike(like),
        Facility.city.ilike(like),
        Facility.district.ilike(like),
        Facility.state.ilike(like),
    )
    rank = case(
        (Facility.facility_name.ilike(f"{text}%"), 0),
        (Facility.facility_name.ilike(like), 1),
        else_=2,
    )
    rows = (
        db.query(Facility)
        .filter(filters)
        .order_by(rank, Facility.facility_name.asc(), Facility.id.asc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": facility.id,
            "facility_name": facility.facility_name,
            "facility_type": facility.facility_type,
            "state": facility.state,
            "district": facility.district,
            "city": facility.city,
            "data_origin": facility.data_origin,
            "verification_status": facility.verification_status,
            "service_domain": facility.service_domain,
            "match_reason": _match_reason(facility, needle),
        }
        for facility in rows
    ]


def _facility_items(db: Session, text: str, limit: int) -> list[dict]:
    return [
        {
            "kind": "facility",
            "id": item["id"],
            "title": item["facility_name"],
            "subtitle": f"{item['facility_type']} · {item['city']}",
            "city": item["city"],
            "state": item["state"],
            "data_origin": item["data_origin"],
            "verification_status": item["verification_status"],
            "service_domain": item["service_domain"],
            "match_reason": item["match_reason"],
            "href": f"/facilities/{item['id']}",
        }
        for item in search_facilities(db, text, limit=limit)
    ]


def _hospital_items(db: Session, text: str, limit: int) -> list[dict]:
    like = f"%{text}%"
    rows = (
        db.query(Hospital, Facility)
        .join(Facility, Facility.id == Hospital.facility_id)
        .filter(Facility.facility_name.ilike(like))
        .order_by(Facility.facility_name.asc())
        .limit(limit)
        .all()
    )
    return [
        {
            "kind": "hospital",
            "id": hospital.id,
            "title": facility.facility_name,
            "subtitle": f"Hospital profile · {facility.city}",
            "city": facility.city,
            "state": facility.state,
            "data_origin": facility.data_origin,
            "verification_status": hospital.verification_status,
            "service_domain": "healthcare",
            "match_reason": "Hospital name",
            "href": f"/healthcare?tab=hospitals&hospital={hospital.id}",
        }
        for hospital, facility in rows
    ]


def _doctor_items(db: Session, text: str, limit: int) -> list[dict]:
    like = f"%{text}%"
    rows = (
        db.query(Doctor, MedicalSpecialization.name)
        .outerjoin(
            MedicalSpecialization, MedicalSpecialization.id == Doctor.specialization_id
        )
        .filter(
            or_(
                Doctor.full_name.ilike(like),
                Doctor.registration_number.ilike(like),
                MedicalSpecialization.name.ilike(like),
            )
        )
        .order_by(Doctor.full_name.asc())
        .limit(limit)
        .all()
    )
    return [
        {
            "kind": "doctor",
            "id": doctor.id,
            "title": doctor.full_name,
            "subtitle": specialization_name or "Doctor",
            "city": None,
            "state": None,
            "data_origin": doctor.data_origin,
            "verification_status": doctor.verification_status,
            "service_domain": "healthcare",
            "match_reason": "Doctor name"
            if text.casefold() in doctor.full_name.casefold()
            else "Specialisation",
            "href": f"/healthcare?tab=doctors&doctor={doctor.id}",
        }
        for doctor, specialization_name in rows
    ]


def _bus_route_items(db: Session, text: str, limit: int) -> list[dict]:
    like = f"%{text}%"
    rows = (
        db.query(BusRoute)
        .filter(
            or_(
                BusRoute.short_name.ilike(like),
                BusRoute.long_name.ilike(like),
                BusRoute.description.ilike(like),
            )
        )
        .order_by(BusRoute.short_name.asc())
        .limit(limit)
        .all()
    )
    return [
        {
            "kind": "bus_route",
            "id": route.id,
            "title": f"Route {route.short_name}",
            "subtitle": route.long_name or "Bus route",
            "city": None,
            "state": None,
            "data_origin": None,
            "verification_status": None,
            "service_domain": "transport",
            "match_reason": "Route number" if text.casefold() in route.short_name.casefold() else "Route name",
            "href": f"/transport?tab=routes&route={route.id}",
        }
        for route in rows
    ]


def _bus_stop_items(db: Session, text: str, limit: int) -> list[dict]:
    like = f"%{text}%"
    rows = (
        db.query(BusStop)
        .filter(or_(BusStop.name.ilike(like), BusStop.code.ilike(like)))
        .order_by(BusStop.name.asc())
        .limit(limit)
        .all()
    )
    return [
        {
            "kind": "bus_stop",
            "id": stop.id,
            "title": stop.name,
            "subtitle": f"Bus stop {stop.code}" if stop.code else "Bus stop",
            "city": None,
            "state": None,
            "data_origin": None,
            "verification_status": stop.verification_status,
            "service_domain": "transport",
            "match_reason": "Stop name",
            "href": f"/transport?tab=stops&stop={stop.id}",
        }
        for stop in rows
    ]


def _train_items(db: Session, text: str, limit: int) -> list[dict]:
    like = f"%{text}%"
    rows = (
        db.query(Train)
        .filter(or_(Train.train_number.ilike(like), Train.train_name.ilike(like)))
        .order_by(Train.train_number.asc())
        .limit(limit)
        .all()
    )
    return [
        {
            "kind": "train",
            "id": train.id,
            "title": f"{train.train_number} {train.train_name}".strip(),
            "subtitle": "Train",
            "city": None,
            "state": None,
            "data_origin": None,
            "verification_status": None,
            "service_domain": "transport",
            "match_reason": "Train number"
            if text.casefold() in train.train_number.casefold()
            else "Train name",
            "href": f"/transport?tab=trains&train={train.id}",
        }
        for train in rows
    ]


def _station_items(db: Session, text: str, limit: int) -> list[dict]:
    like = f"%{text}%"
    rows = (
        db.query(RailwayStation)
        .filter(
            or_(RailwayStation.name.ilike(like), RailwayStation.code.ilike(like))
        )
        .order_by(RailwayStation.name.asc())
        .limit(limit)
        .all()
    )
    return [
        {
            "kind": "railway_station",
            "id": station.id,
            "title": station.name,
            "subtitle": f"Railway station {station.code}" if station.code else "Railway station",
            "city": None,
            "state": None,
            "data_origin": None,
            "verification_status": None,
            "service_domain": "transport",
            "match_reason": "Station name",
            "href": f"/transport?tab=stations&station={station.id}",
        }
        for station in rows
    ]


def search_all(db: Session, query: str, limit: int = 5) -> dict:
    text = " ".join((query or "").split())
    if len(text) < 2:
        return {"query": text, "total": 0, "groups": []}
    builders = [
        ("facility", "Facilities", _facility_items),
        ("hospital", "Hospitals", _hospital_items),
        ("doctor", "Doctors", _doctor_items),
        ("bus_route", "Bus routes", _bus_route_items),
        ("bus_stop", "Bus stops", _bus_stop_items),
        ("train", "Trains", _train_items),
        ("railway_station", "Railway stations", _station_items),
    ]
    groups = []
    total = 0
    for kind, label, builder in builders:
        items = builder(db, text, limit)
        total += len(items)
        if items:
            groups.append({"kind": kind, "label": label, "items": items})
    return {"query": text, "total": total, "groups": groups}
