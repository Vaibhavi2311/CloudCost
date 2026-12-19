"""Recommendation list and detail."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_viewer
from app.api.serializers import recommendation_out
from app.api.utils import resolve_recommendation
from app.db.session import get_db
from app.models import Recommendation, User

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.get("")
def list_recommendations(
    account_id: int | None = None,
    status_filter: str | None = Query(None, alias="status"),
    risk: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(require_viewer),
) -> dict:
    query = select(Recommendation)
    if account_id is not None:
        query = query.where(Recommendation.account_id == account_id)
    if status_filter:
        query = query.where(Recommendation.status == status_filter)
    if risk:
        query = query.where(Recommendation.risk == risk)
    rows = db.scalars(
        query.order_by(Recommendation.estimated_monthly_savings.desc()).limit(limit)
    ).all()
    total_savings = round(sum(float(rec.estimated_monthly_savings or 0) for rec in rows), 2)
    return {
        "items": [recommendation_out(rec) for rec in rows],
        "count": len(rows),
        "total_monthly_savings": total_savings,
    }


@router.get("/{recommendation_id}")
def get_recommendation(
    recommendation_id: int, db: Session = Depends(get_db), _: User = Depends(require_viewer)
) -> dict:
    return recommendation_out(resolve_recommendation(db, recommendation_id))
