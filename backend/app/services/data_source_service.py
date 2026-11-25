"""Data-source registry: validation, CRUD and audit logging."""
from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

from app.models import (
    BusRoute,
    BusStop,
    DataSource,
    Facility,
    RailwayStation,
    Train,
    User,
)
from app.services import audit_service
from app.utils.dates import utcnow


class DataSourceError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _source_metrics(db: Session, source_ids: list[int]) -> dict[int, dict]:
    metrics = {
        source_id: {
            "facility_count": 0,
            "transport_count": 0,
            "record_count": 0,
            "verified_count": 0,
            "unverified_count": 0,
            "category_counts": {},
            "cities": set(),
        }
        for source_id in source_ids
    }
    if not source_ids:
        return metrics

    def add(source_id, category, city, verification, *, include_category=True):
        item = metrics.get(source_id)
        if item is None:
            return
        if include_category:
            item["category_counts"][category] = item["category_counts"].get(category, 0) + 1
        if city and city != "Not specified":
            item["cities"].add(city)
        if verification == "verified":
            item["verified_count"] += 1
        else:
            item["unverified_count"] += 1

    facility_rows = (
        db.query(
            Facility.data_source_id,
            Facility.facility_type,
            Facility.city,
            Facility.verification_status,
        )
        .filter(Facility.data_source_id.in_(source_ids))
        .all()
    )
    for source_id, category, city, verification in facility_rows:
        add(source_id, category, city, verification)
        metrics[source_id]["facility_count"] += 1

    stop_rows = (
        db.query(BusStop.data_source_id, BusStop.mode, BusStop.city, BusStop.verification_status)
        .filter(BusStop.data_source_id.in_(source_ids))
        .all()
    )
    facility_categories = {
        (source_id, category) for source_id, category, _, _ in facility_rows
    }
    for source_id, mode, city, verification in stop_rows:
        category = "Metro Station" if mode == "metro" else "Bus Stop"
        add(
            source_id,
            category,
            city,
            verification,
            include_category=(source_id, category) not in facility_categories,
        )
        metrics[source_id]["transport_count"] += 1

    route_rows = (
        db.query(BusRoute.data_source_id, BusRoute.route_type, BusRoute.city)
        .filter(BusRoute.data_source_id.in_(source_ids))
        .all()
    )
    for source_id, route_type, city in route_rows:
        category = "Metro Route" if route_type == "metro" else "Bus Route"
        add(
            source_id,
            category,
            city,
            "unverified",
            include_category=(source_id, category) not in facility_categories,
        )
        metrics[source_id]["transport_count"] += 1

    station_rows = (
        db.query(
            RailwayStation.data_source_id,
            RailwayStation.city,
            RailwayStation.verification_status,
        )
        .filter(RailwayStation.data_source_id.in_(source_ids))
        .all()
    )
    for source_id, city, verification in station_rows:
        add(
            source_id,
            "Railway Station",
            city,
            verification,
            include_category=(source_id, "Railway Station") not in facility_categories,
        )
        metrics[source_id]["transport_count"] += 1

    train_count = (
        db.query(Train.data_source_id, func.count(Train.id))
        .filter(Train.data_source_id.in_(source_ids))
        .group_by(Train.data_source_id)
        .all()
    )
    for source_id, count in train_count:
        for _ in range(int(count)):
            add(
                source_id,
                "Train",
                None,
                "unverified",
                include_category=(source_id, "Train") not in facility_categories,
            )
        metrics[source_id]["transport_count"] += int(count)

    for item in metrics.values():
        item["record_count"] = item["facility_count"] + item["transport_count"]
        item["city_coverage"] = sorted(item.pop("cities"), key=str.casefold)
    return metrics


def _payload(
    source: DataSource,
    created_by_name: str | None,
    metrics: dict | None = None,
    updated_by_name: str | None = None,
) -> dict:
    return {
        "id": source.id,
        "name": source.name,
        "kind": source.kind,
        "provider": source.provider,
        "source_type": source.source_type,
        "homepage_url": source.homepage_url,
        "api_endpoint": source.api_endpoint,
        "terms_url": source.terms_url,
        "terms_notes": source.terms_notes,
        "license_name": source.license_name,
        "license_url": source.license_url,
        "attribution": source.attribution,
        "is_authorized": source.is_authorized,
        "authorization_notes": source.authorization_notes,
        "last_sync_at": source.last_sync_at,
        "last_sync_status": source.last_sync_status,
        "last_sync_message": source.last_sync_message,
        "last_sync_count": source.last_sync_count,
        "created_by_id": source.created_by_id,
        "created_by_name": created_by_name,
        "updated_by_id": source.updated_by_id,
        "updated_by_name": updated_by_name,
        **(metrics or {}),
        "created_at": source.created_at,
        "updated_at": source.updated_at,
    }


def list_sources(db: Session) -> list[dict]:
    creator = aliased(User)
    updater = aliased(User)
    rows = (
        db.query(DataSource, creator.name, updater.name)
        .outerjoin(creator, creator.id == DataSource.created_by_id)
        .outerjoin(updater, updater.id == DataSource.updated_by_id)
        .order_by(DataSource.name.asc())
        .all()
    )
    metrics = _source_metrics(db, [source.id for source, _, _ in rows])
    return [
        _payload(source, creator_name, metrics.get(source.id), updated_by_name=updater_name)
        for source, creator_name, updater_name in rows
    ]


def get_source(db: Session, source_id: int) -> DataSource:
    source = db.get(DataSource, source_id)
    if source is None:
        raise DataSourceError(404, f"Data source {source_id} was not found")
    return source


def get_source_payload(db: Session, source_id: int) -> dict:
    source = get_source(db, source_id)
    creator_name = (
        db.query(User.name).filter(User.id == source.created_by_id).scalar()
        if source.created_by_id
        else None
    )
    updater_name = (
        db.query(User.name).filter(User.id == source.updated_by_id).scalar()
        if source.updated_by_id
        else None
    )
    metrics = _source_metrics(db, [source.id])
    return _payload(
        source, creator_name, metrics.get(source.id), updated_by_name=updater_name
    )


def _validate_authorization(kind: str, is_authorized: bool, notes: str | None) -> None:
    if kind == "authorized_feed" and not (is_authorized or notes):
        raise DataSourceError(
            422,
            "An authorized feed requires either is_authorized=true or documented "
            "authorization notes",
        )


def _check_name_available(db: Session, name: str, exclude_id: int | None = None) -> None:
    query = db.query(DataSource.id).filter(func.lower(DataSource.name) == name.casefold())
    if exclude_id is not None:
        query = query.filter(DataSource.id != exclude_id)
    if query.first() is not None:
        raise DataSourceError(409, f"A data source named '{name}' already exists")


def create_source(
    db: Session,
    values: dict,
    *,
    actor: User,
    ip_address: str | None = None,
) -> dict:
    _validate_authorization(
        values.get("kind", "open_data"),
        bool(values.get("is_authorized", False)),
        values.get("authorization_notes"),
    )
    _check_name_available(db, values["name"])
    source = DataSource(
        name=values["name"],
        kind=values.get("kind", "open_data"),
        provider=values.get("provider", "") or "",
        source_type=values.get("source_type"),
        homepage_url=values.get("homepage_url"),
        api_endpoint=values.get("api_endpoint"),
        terms_url=values.get("terms_url"),
        terms_notes=values.get("terms_notes"),
        license_name=values.get("license_name"),
        license_url=values.get("license_url"),
        attribution=values.get("attribution"),
        is_authorized=bool(values.get("is_authorized", False)),
        authorization_notes=values.get("authorization_notes"),
        created_by_id=actor.id,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    db.add(source)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise DataSourceError(409, "A data source with this name already exists") from None
    audit_service.record(
        db,
        "data_source_created",
        actor=actor,
        target_type="data_source",
        target_id=source.id,
        detail=f"Created data source '{source.name}' ({source.kind})",
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(source)
    return _payload(source, actor.name)


def update_source(
    db: Session,
    source_id: int,
    values: dict,
    *,
    actor: User,
    ip_address: str | None = None,
) -> dict:
    source = get_source(db, source_id)
    changes = dict(values)
    for field in ("name", "kind", "provider", "is_authorized"):
        if changes.get(field) is None:
            changes.pop(field, None)
    changes["updated_by_id"] = actor.id
    if "name" in changes:
        _check_name_available(db, changes["name"], exclude_id=source_id)
    next_kind = changes.get("kind", source.kind)
    next_authorized = changes.get("is_authorized", source.is_authorized)
    next_notes = changes.get("authorization_notes", source.authorization_notes)
    _validate_authorization(next_kind, bool(next_authorized), next_notes)

    for field, value in changes.items():
        setattr(source, field, value)
    source.updated_at = utcnow()
    audit_service.record(
        db,
        "data_source_updated",
        actor=actor,
        target_type="data_source",
        target_id=source.id,
        detail=f"Updated data source '{source.name}': {', '.join(sorted(changes))}",
        ip_address=ip_address,
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise DataSourceError(409, "A data source with this name already exists") from None
    db.refresh(source)
    creator_name = (
        db.query(User.name).filter(User.id == source.created_by_id).scalar()
        if source.created_by_id
        else None
    )
    updater_name = (
        db.query(User.name).filter(User.id == source.updated_by_id).scalar()
        if source.updated_by_id
        else None
    )
    metrics = _source_metrics(db, [source.id])
    return _payload(
        source, creator_name, metrics.get(source.id), updated_by_name=updater_name
    )


def delete_source(
    db: Session,
    source_id: int,
    *,
    actor: User,
    detach_facilities: bool = False,
    ip_address: str | None = None,
) -> dict:
    source = get_source(db, source_id)
    metrics = _source_metrics(db, [source.id]).get(source.id, {})
    attached = metrics.get("record_count", 0)
    facility_count = metrics.get("facility_count", 0)
    if attached and not detach_facilities:
        raise DataSourceError(
            409,
            f"{attached} records still reference this data source. Deleting it would "
            "lose their provenance; detach them explicitly if that is intended.",
        )
    if detach_facilities:
        for model in (Facility, BusStop, BusRoute, RailwayStation, Train):
            db.query(model).filter(model.data_source_id == source.id).update(
                {model.data_source_id: None}, synchronize_session=False
            )
    audit_service.record(
        db,
        "data_source_deleted",
        actor=actor,
        target_type="data_source",
        target_id=source.id,
        detail=(
            f"Deleted data source '{source.name}'"
            + (f" and detached {attached} records" if attached else "")
        ),
        ip_address=ip_address,
    )
    db.delete(source)
    db.commit()
    return {
        "message": f"Data source '{source.name}' was deleted",
        "data_source_id": source_id,
        "detached_facilities": facility_count if detach_facilities else 0,
    }
