"""Read-only inventory endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import require_viewer
from app.api.serializers import finding_out, recommendation_out, resource_out
from app.db.session import get_db
from app.models import Finding, Recommendation, Resource, User

router = APIRouter(prefix="/resources", tags=["resources"])


@router.get("")
def list_resources(
    account_id: int | None = None,
    resource_type: str | None = None,
    state: str | None = None,
    search: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(require_viewer),
) -> dict:
    query = select(Resource)
    if account_id is not None:
        query = query.where(Resource.account_id == account_id)
    if resource_type in {"ec2", "ebs"}:
        query = query.where(Resource.resource_type == resource_type)
    if state:
        query = query.where(Resource.state == state)
    if search:
        needle = f"%{search.lower()}%"
        query = query.where(
            or_(
                func.lower(Resource.name).like(needle),
                func.lower(Resource.resource_id).like(needle),
                func.lower(Resource.region).like(needle),
            )
        )
    total = int(db.scalar(select(func.count()).select_from(query.subquery())) or 0)
    rows = db.scalars(
        query.order_by(Resource.monthly_cost.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return {
        "items": [resource_out(row) for row in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": max(1, (total + page_size - 1) // page_size),
    }


@router.get("/{resource_id}")
def get_resource(
    resource_id: int, db: Session = Depends(get_db), _: User = Depends(require_viewer)
) -> dict:
    resource = db.get(Resource, resource_id)
    if resource is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Resource not found.")
    findings = db.scalars(
        select(Finding).where(Finding.resource_pk == resource.id).order_by(Finding.monthly_waste.desc())
    ).all()
    recommendations = []
    for finding in findings:
        rec = db.scalar(select(Recommendation).where(Recommendation.finding_id == finding.id))
        if rec:
            recommendations.append(recommendation_out(rec))
    return {
        "resource": resource_out(resource),
        "findings": [finding_out(finding) for finding in findings],
        "recommendations": recommendations,
    }


@router.get("/{resource_id}/findings")
def resource_findings(
    resource_id: int, db: Session = Depends(get_db), _: User = Depends(require_viewer)
) -> list[dict]:
    if db.get(Resource, resource_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Resource not found.")
    findings = db.scalars(select(Finding).where(Finding.resource_pk == resource_id)).all()
    return [finding_out(finding) for finding in findings]
