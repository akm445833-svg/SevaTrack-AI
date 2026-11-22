"""Model lifecycle endpoints: status monitoring and administrator registry actions."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.database.session import get_db
from app.models import User
from app.schemas.ml import (
    MLStatusResponse,
    ModelRegistryList,
    ModelRegistryRead,
    RegisterCandidateRequest,
    RegistryDecisionRequest,
)
from app.services import audit_service, model_registry_service, notification_service

router = APIRouter(tags=["Model Lifecycle"])


def _audit(
    db: Session, request: Request, admin: User, action: str, entry
) -> None:
    audit_service.record(
        db,
        action,
        actor=admin,
        target_type="model_registry",
        target_id=entry.id,
        detail=f"version={entry.version} status={entry.status}",
        ip_address=audit_service.client_ip(request),
    )
    db.commit()


@router.get("/ml/status", response_model=MLStatusResponse)
def ml_status(db: Session = Depends(get_db)) -> MLStatusResponse:
    """Public transparency view of the served model, dataset and prediction coverage."""
    return MLStatusResponse(**model_registry_service.build_status(db))


@router.get(
    "/admin/ml/registry",
    response_model=ModelRegistryList,
    dependencies=[Depends(require_admin)],
)
def list_registry(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> ModelRegistryList:
    entries = model_registry_service.list_entries(db, limit=limit)
    return ModelRegistryList(
        items=[ModelRegistryRead.model_validate(entry) for entry in entries]
    )


@router.post(
    "/admin/ml/candidates/register",
    response_model=ModelRegistryRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
def register_candidate(
    payload: RegisterCandidateRequest,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> ModelRegistryRead:
    entry = model_registry_service.register_candidate(db, version=payload.version)
    _audit(db, request, admin, "model.register", entry)
    return ModelRegistryRead.model_validate(entry)


@router.post(
    "/admin/ml/registry/{entry_id}/approve",
    response_model=ModelRegistryRead,
    dependencies=[Depends(require_admin)],
)
def approve_candidate(
    entry_id: int,
    payload: RegistryDecisionRequest,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> ModelRegistryRead:
    entry = model_registry_service.approve_entry(
        db, entry_id, admin=admin, notes=payload.notes
    )
    _audit(db, request, admin, "model.approve", entry)
    return ModelRegistryRead.model_validate(entry)


@router.post(
    "/admin/ml/registry/{entry_id}/reject",
    response_model=ModelRegistryRead,
    dependencies=[Depends(require_admin)],
)
def reject_candidate(
    entry_id: int,
    payload: RegistryDecisionRequest,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> ModelRegistryRead:
    entry = model_registry_service.reject_entry(db, entry_id, notes=payload.notes)
    _audit(db, request, admin, "model.reject", entry)
    return ModelRegistryRead.model_validate(entry)


@router.post(
    "/admin/ml/registry/{entry_id}/activate",
    response_model=ModelRegistryRead,
    dependencies=[Depends(require_admin)],
)
def activate_candidate(
    entry_id: int,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> ModelRegistryRead:
    entry = model_registry_service.activate_entry(db, entry_id)
    _audit(db, request, admin, "model.activate", entry)
    notification_service.notify_admins(
        db,
        category="model",
        event="model_activated",
        title=f"Model version {entry.version} is now active",
        message=f"{admin.name} activated model version {entry.version} for predictions.",
        link="/analytics",
        payload={"registry_id": entry.id, "version": entry.version},
        exclude_user_id=admin.id,
    )
    return ModelRegistryRead.model_validate(entry)
