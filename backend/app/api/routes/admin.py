"""Administrator-only monitoring endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.database.session import get_db
from app.schemas.dashboard import RiskItem
from app.services import dashboard_service
from app.services.prediction_service import refresh_predictions

router = APIRouter(
    prefix="/admin", tags=["Administrator"], dependencies=[Depends(require_admin)]
)


@router.get("/risks", response_model=list[RiskItem])
def high_risk_facilities(
    limit: int = Query(default=50, ge=1, le=200),
    risk: str | None = Query(default=None, pattern="^(Low|Moderate|High|Critical)$"),
    db: Session = Depends(get_db),
) -> list[RiskItem]:
    return [RiskItem(**item) for item in dashboard_service.build_risk_list(db, limit=limit, risk=risk)]


@router.post("/predictions/refresh")
def refresh_all_predictions(db: Session = Depends(get_db)) -> dict:
    created = refresh_predictions(db)
    return {
        "updated": created,
        "message": f"Generated {created} new prediction snapshots",
    }
