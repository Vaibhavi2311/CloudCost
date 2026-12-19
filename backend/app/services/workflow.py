"""Approval and rejection workflow. Admin-only decisions."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ActionRequest, AuditLog, Recommendation
from app.services import audit


class WorkflowError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _request_for(db: Session, rec: Recommendation) -> ActionRequest:
    request = db.scalar(select(ActionRequest).where(ActionRequest.recommendation_id == rec.id))
    if request is None:
        request = ActionRequest(
            recommendation_id=rec.id,
            account_id=rec.account_id,
            requested_by="system",
            status="pending",
        )
        db.add(request)
        db.flush()
    return request


def decide(
    db: Session,
    rec: Recommendation,
    *,
    decision: str,
    actor_email: str,
    actor_role: str,
    reason: str = "",
    ip_address: str = "",
) -> ActionRequest:
    if actor_role != "admin":
        raise WorkflowError("Only an administrator can approve or reject actions.", 403)
    if decision not in {"approve", "reject"}:
        raise WorkflowError("Decision must be 'approve' or 'reject'.", 400)
    if rec.status != "pending_approval":
        raise WorkflowError(f"Recommendation is '{rec.status}', so it cannot be decided again.", 409)
    if decision == "reject" and not reason.strip():
        raise WorkflowError("A rejection reason is required.", 400)

    request = _request_for(db, rec)
    now = datetime.now(timezone.utc)
    if decision == "approve":
        rec.status = "approved"
        request.decision = "approved"
        request.status = "approved"
        request.decision_reason = reason.strip()
        request.decided_by = actor_email
        request.decided_at = now
        action = "approval.approved"
    else:
        rec.status = "rejected"
        request.decision = "rejected"
        request.status = "rejected"
        request.decision_reason = reason.strip()
        request.decided_by = actor_email
        request.decided_at = now
        action = "approval.rejected"

    audit.log(
        db,
        action=action,
        actor_email=actor_email,
        actor_role=actor_role,
        entity_type="recommendation",
        entity_id=rec.id,
        details={
            "title": rec.title,
            "action_type": rec.action_type,
            "monthly_savings": float(rec.estimated_monthly_savings or 0),
            "reason": reason.strip(),
        },
        ip_address=ip_address,
    )
    db.commit()
    return request


def pending_queue(db: Session, account_id: int | None = None) -> list[Recommendation]:
    query = select(Recommendation).where(Recommendation.status == "pending_approval")
    if account_id is not None:
        query = query.where(Recommendation.account_id == account_id)
    return list(db.scalars(query.order_by(Recommendation.estimated_monthly_savings.desc())).all())


def history(db: Session, limit: int = 50) -> list[ActionRequest]:
    return list(
        db.scalars(select(ActionRequest).order_by(ActionRequest.requested_at.desc()).limit(limit)).all()
    )


def audit_trail(db: Session, limit: int = 100, action_prefix: str | None = None) -> list[AuditLog]:
    query = select(AuditLog)
    if action_prefix:
        query = query.where(AuditLog.action.startswith(action_prefix))
    return list(db.scalars(query.order_by(AuditLog.created_at.desc()).limit(limit)).all())
