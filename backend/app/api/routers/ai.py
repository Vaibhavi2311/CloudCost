"""AI explanation endpoints. Read-only: they never change cloud state."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import client_ip, require_viewer
from app.api.utils import resolve_account
from app.core.config import settings
from app.db.session import get_db
from app.models import User
from app.services import analytics, audit
from app.services.ai import engine
from app.services.ai.llm_client import LLMClient

router = APIRouter(prefix="/ai", tags=["ai"])


def _payload(result: engine.AIResult, action: str) -> dict:
    return {
        "action": action,
        "explanation": result.explanation,
        "impact": result.impact,
        "steps": result.steps,
        "provider": result.provider,
        "model": result.model,
        "ai_generated": result.ai_generated,
        "validation_notes": result.validation_notes,
    }


@router.get("/status")
def status(_: User = Depends(require_viewer)) -> dict:
    client = LLMClient()
    return {
        "enabled": client.available,
        "provider": client.provider_name,
        "model": settings.llm_model if client.available else "rule-based",
        "demo_mode": settings.demo_mode,
        "real_execution_allowed": settings.allow_real_execution,
    }


@router.post("/spend-summary")
def spend_summary(
    request: Request,
    account_id: int | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_viewer),
) -> dict:
    account = resolve_account(db, account_id)
    summary = analytics.spend_summary(db, account)
    result = engine.spend_summary(summary)
    audit.log(
        db,
        action="ai.spend_summary",
        actor_email=user.email,
        actor_role=user.role,
        entity_type="aws_account",
        entity_id=account.id,
        details={"provider": result.provider, "ai_generated": result.ai_generated},
        ip_address=client_ip(request),
    )
    db.commit()
    return _payload(result, "spend_summary")


@router.post("/cost-spike")
def cost_spike(
    request: Request,
    account_id: int | None = None,
    window_days: int = Query(7, ge=3, le=30),
    db: Session = Depends(get_db),
    user: User = Depends(require_viewer),
) -> dict:
    account = resolve_account(db, account_id)
    spike = analytics.detect_spike(db, account.id, window_days=window_days)
    biggest = spike["biggest"]
    facts = {
        "service": biggest["service"],
        "delta": biggest["delta"],
        "change_percent": biggest["change_percent"],
        "window": spike["window"],
        "services": spike["services"],
    }
    result = engine.explain_spike(facts)
    audit.log(
        db,
        action="ai.cost_spike",
        actor_email=user.email,
        actor_role=user.role,
        entity_type="aws_account",
        entity_id=account.id,
        details={"provider": result.provider, "service": biggest["service"]},
        ip_address=client_ip(request),
    )
    db.commit()
    return {**_payload(result, "cost_spike"), "data": spike}
