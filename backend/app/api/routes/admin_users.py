"""Administrator user management and audit trail endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.constants import AUDIT_ACTIONS, USER_ROLES
from app.database.session import get_db
from app.models import User
from app.schemas.auth import (
    AuditLogListResponse,
    AuditLogRead,
    UserListResponse,
    UserRead,
    UserUpdateRequest,
)
from app.services import audit_service, auth_service

router = APIRouter(
    prefix="/admin",
    tags=["Administrator"],
    dependencies=[Depends(require_admin)],
)


@router.get("/users", response_model=UserListResponse)
def list_users(
    search: str | None = Query(default=None, max_length=120),
    role: str | None = Query(default=None, pattern="^(citizen|admin)$"),
    locked: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
) -> UserListResponse:
    items, total = auth_service.list_users(
        db,
        search=search,
        role=role,
        locked=locked,
        page=page,
        page_size=page_size,
    )
    pages = (total + page_size - 1) // page_size if total else 0
    return UserListResponse(
        items=[UserRead(**item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


@router.patch("/users/{user_id}", response_model=UserRead)
def update_user(
    user_id: int,
    payload: UserUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> UserRead:
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail=f"User {user_id} was not found")
    updated = auth_service.update_user(
        db,
        actor=admin,
        target=target,
        role=payload.role,
        is_locked=payload.is_locked,
        ip_address=audit_service.client_ip(request),
    )
    return UserRead(**updated)


@router.get("/users/meta/options")
def user_options() -> dict:
    return {"roles": USER_ROLES}


@router.get("/audit-logs", response_model=AuditLogListResponse)
def list_audit_logs(
    action: str | None = Query(default=None, max_length=60),
    actor_id: int | None = Query(default=None, ge=1),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> AuditLogListResponse:
    items, total = auth_service.list_audit_logs(
        db,
        action=action,
        actor_id=actor_id,
        page=page,
        page_size=page_size,
    )
    pages = (total + page_size - 1) // page_size if total else 0
    return AuditLogListResponse(
        items=[AuditLogRead(**item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


@router.get("/audit-logs/meta/actions")
def audit_actions() -> dict:
    return {"actions": AUDIT_ACTIONS}
