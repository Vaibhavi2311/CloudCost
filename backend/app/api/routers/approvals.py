"""Approval queue, decisions, execution and audit trail."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import client_ip, require_admin, require_operator, require_viewer
from app.api.serializers import action_request_out, audit_out, recommendation_out
from app.api.utils import resolve_recommendation
from app.db.session import get_db
from app.models import ActionRequest, AuditLog, Recommendation, User
from app.schemas import DecisionIn, ExecuteIn, ExecuteOut
from app.services import executor, workflow

router = APIRouter(tags=["approvals"])


@router.get("/approvals")
def approval_queue(
    account_id: int | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_viewer),
) -> dict:
    queue = workflow.pending_queue(db, account_id)
    items = []
    for rec in queue:
        request = db.scalar(select(ActionRequest).where(ActionRequest.recommendation_id == rec.id))
        items.append({"recommendation": recommendation_out(rec), "request": action_request_out(request) if request else None})
    total = round(sum(float(rec.estimated_monthly_savings or 0) for rec in queue), 2)
    return {"items": items, "count": len(items), "total_monthly_savings": total}


@router.get("/approvals/history")
def approval_history(
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(require_operator),
) -> list[dict]:
    return [action_request_out(request) for request in workflow.history(db, limit=limit)]


@router.get("/approvals/{recommendation_id}")
def approval_detail(
    recommendation_id: int, db: Session = Depends(get_db), _: User = Depends(require_viewer)
) -> dict:
    rec = resolve_recommendation(db, recommendation_id)
    request = db.scalar(select(ActionRequest).where(ActionRequest.recommendation_id == rec.id))
    return {
        "recommendation": recommendation_out(rec),
        "request": action_request_out(request) if request else None,
    }


@router.post("/approvals/{recommendation_id}/approve")
def approve(
    recommendation_id: int,
    payload: DecisionIn,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    rec = resolve_recommendation(db, recommendation_id)
    try:
        action_request = workflow.decide(
            db,
            rec,
            decision="approve",
            actor_email=admin.email,
            actor_role=admin.role,
            reason=payload.reason,
            ip_address=client_ip(request),
        )
    except workflow.WorkflowError as exc:
        from fastapi import HTTPException

        raise HTTPException(exc.status_code, exc.message) from exc
    return {"recommendation": recommendation_out(rec), "request": action_request_out(action_request)}


@router.post("/approvals/{recommendation_id}/reject")
def reject(
    recommendation_id: int,
    payload: DecisionIn,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    rec = resolve_recommendation(db, recommendation_id)
    try:
        action_request = workflow.decide(
            db,
            rec,
            decision="reject",
            actor_email=admin.email,
            actor_role=admin.role,
            reason=payload.reason,
            ip_address=client_ip(request),
        )
    except workflow.WorkflowError as exc:
        from fastapi import HTTPException

        raise HTTPException(exc.status_code, exc.message) from exc
    return {"recommendation": recommendation_out(rec), "request": action_request_out(action_request)}


@router.post("/approvals/{recommendation_id}/execute", response_model=ExecuteOut)
def execute(
    recommendation_id: int,
    payload: ExecuteIn,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> ExecuteOut:
    from fastapi import HTTPException

    rec = resolve_recommendation(db, recommendation_id)
    try:
        result = executor.execute_action(
            db,
            rec,
            actor_email=admin.email,
            actor_role=admin.role,
            dry_run=payload.dry_run,
            confirmation=payload.confirmation,
            ip_address=client_ip(request),
        )
    except executor.ExecutionError as exc:
        raise HTTPException(exc.status_code, exc.message) from exc
    return ExecuteOut(**result)


@router.get("/audit-logs")
def audit_logs(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    action: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_operator),
) -> dict:
    query = select(AuditLog)
    if action:
        query = query.where(AuditLog.action.like(f"{action}%"))
    rows = db.scalars(
        query.order_by(AuditLog.created_at.desc()).offset(offset).limit(limit)
    ).all()
    total = db.scalar(select(func.count()).select_from(AuditLog))
    return {"items": [audit_out(entry) for entry in rows], "total": int(total or 0)}
