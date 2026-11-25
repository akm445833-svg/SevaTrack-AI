"""Grounded, read-only Smart Citizen Assistant endpoint."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.api.deps import bearer_scheme, get_current_user
from app.database.session import get_db
from app.models import User
from app.schemas.assistant import AssistantQuery, AssistantResponse
from app.services import assistant_service

router = APIRouter(prefix="/assistant", tags=["Assistant"])


def _optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User | None:
    if credentials is None:
        return None
    return get_current_user(credentials, db)


@router.post("/query", response_model=AssistantResponse)
def query_assistant(
    query: AssistantQuery,
    db: Session = Depends(get_db),
    user: User | None = Depends(_optional_user),
) -> AssistantResponse:
    return assistant_service.answer_query(db, query, user)
