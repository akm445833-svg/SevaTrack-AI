"""Import-run ledger: history, error reports and freshness monitoring."""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session, aliased

from app.models import DataSource, ImportRun, User
from app.utils.dates import utcnow


def record_run(
    db: Session,
    *,
    source_id: int | None,
    kind: str,
    status: str,
    actor: User | None = None,
    filename: str | None = None,
    total: int = 0,
    accepted: int = 0,
    duplicates: int = 0,
    rejected: int = 0,
    message: str | None = None,
    issues: list[dict[str, Any]] | None = None,
) -> ImportRun:
    started = utcnow()
    run = ImportRun(
        data_source_id=source_id,
        kind=kind,
        status=status,
        filename=(filename or "")[:255] or None,
        total_rows=total,
        accepted=accepted,
        duplicates=duplicates,
        rejected=rejected,
        message=(message or "")[:500] or None,
        issues=json.dumps(issues or [])[:60000],
        created_by_id=actor.id if actor is not None else None,
        started_at=started,
        finished_at=started,
        created_at=started,
    )
    db.add(run)
    return run


def _payload(run: ImportRun, source_name: str | None, actor_name: str | None) -> dict:
    try:
        issues = json.loads(run.issues) if run.issues else []
    except ValueError:
        issues = []
    return {
        "id": run.id,
        "data_source_id": run.data_source_id,
        "source_name": source_name,
        "kind": run.kind,
        "status": run.status,
        "filename": run.filename,
        "total_rows": run.total_rows,
        "accepted": run.accepted,
        "duplicates": run.duplicates,
        "rejected": run.rejected,
        "message": run.message,
        "issues": issues,
        "created_by_id": run.created_by_id,
        "created_by_name": actor_name,
        "started_at": run.started_at,
        "finished_at": run.finished_at,
        "created_at": run.created_at,
    }


def list_runs(
    db: Session,
    *,
    limit: int = 50,
    source_id: int | None = None,
    status_filter: str | None = None,
) -> list[dict]:
    actor = aliased(User)
    query = (
        db.query(ImportRun, DataSource.name, actor.name)
        .outerjoin(DataSource, DataSource.id == ImportRun.data_source_id)
        .outerjoin(actor, actor.id == ImportRun.created_by_id)
    )
    if source_id is not None:
        query = query.filter(ImportRun.data_source_id == source_id)
    if status_filter:
        query = query.filter(ImportRun.status == status_filter)
    rows = query.order_by(ImportRun.created_at.desc(), ImportRun.id.desc()).limit(limit).all()
    return [
        _payload(run, source_name, actor_name)
        for run, source_name, actor_name in rows
    ]


def summary(db: Session) -> dict:
    counts = {
        status: int(count)
        for status, count in db.query(ImportRun.status, func.count(ImportRun.id)).group_by(
            ImportRun.status
        )
    }
    last_run = (
        db.query(ImportRun).order_by(ImportRun.created_at.desc(), ImportRun.id.desc()).first()
    )
    return {
        "total": sum(counts.values()),
        "by_status": counts,
        "failures": counts.get("failed", 0),
        "partial": counts.get("partial", 0),
        "last_run_at": last_run.created_at if last_run else None,
        "last_run_status": last_run.status if last_run else None,
    }
