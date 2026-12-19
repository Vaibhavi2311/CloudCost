"""Analytics dashboard data."""

from __future__ import annotations

from collections import defaultdict

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import require_viewer
from app.api.serializers import account_out, audit_out
from app.api.utils import resolve_account
from app.core.config import settings
from app.db.session import get_db
from app.models import AuditLog, Finding, Resource, User
from app.services import analytics, forecast
from app.services.ai.llm_client import LLMClient

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


def _inventory(db: Session, account_id: int) -> dict:
    ec2 = int(db.scalar(select(func.count()).select_from(Resource).where(
        Resource.account_id == account_id, Resource.resource_type == "ec2")) or 0)
    ebs = int(db.scalar(select(func.count()).select_from(Resource).where(
        Resource.account_id == account_id, Resource.resource_type == "ebs")) or 0)
    run_rate = float(db.scalar(select(func.sum(Resource.monthly_cost)).where(
        Resource.account_id == account_id)) or 0)
    unattached = int(db.scalar(select(func.count()).select_from(Resource).where(
        Resource.account_id == account_id, Resource.resource_type == "ebs", Resource.attached.is_(False))) or 0)
    idle = int(db.scalar(select(func.count()).select_from(Finding).where(
        Finding.account_id == account_id, Finding.rule_id.in_(["EC2_IDLE", "EC2_STOPPED_WITH_DISK"]),
        Finding.status == "open")) or 0)
    regions = [row for row in db.scalars(
        select(Resource.region).where(Resource.account_id == account_id).distinct()).all()]
    return {
        "ec2": ec2,
        "ebs": ebs,
        "monthly_run_rate": round(run_rate, 2),
        "unattached_volumes": unattached,
        "idle_instances": idle,
        "regions": sorted(regions),
    }


def _findings_breakdown(db: Session, account_id: int) -> dict:
    rows = db.execute(
        select(Finding.severity, func.count(), func.sum(Finding.monthly_waste))
        .where(Finding.account_id == account_id, Finding.status == "open")
        .group_by(Finding.severity)
    ).all()
    by_severity = {severity: {"count": int(count), "waste": round(float(waste or 0), 2)} for severity, count, waste in rows}
    rule_rows = db.execute(
        select(Finding.rule_id, func.count(), func.sum(Finding.monthly_waste))
        .where(Finding.account_id == account_id, Finding.status == "open")
        .group_by(Finding.rule_id)
        .order_by(func.sum(Finding.monthly_waste).desc())
    ).all()
    return {
        "by_severity": by_severity,
        "by_rule": [
            {"rule_id": rule, "count": int(count), "waste": round(float(waste or 0), 2)}
            for rule, count, waste in rule_rows
        ],
    }


@router.get("/overview")
def overview(
    account_id: int | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_viewer),
) -> dict:
    account = resolve_account(db, account_id)
    summary = analytics.spend_summary(db, account)
    projection = forecast.forecast_account(db, account.id)
    client = LLMClient()
    recent = db.scalars(
        select(AuditLog).where(AuditLog.action != "auth.login").order_by(AuditLog.created_at.desc()).limit(8)
    ).all()
    return {
        "account": account_out(account),
        "demo_mode": settings.demo_mode,
        "ai": {
            "enabled": client.available,
            "provider": client.provider_name,
            "model": settings.llm_model if client.available else "rule-based",
        },
        "spend": {
            "month_to_date": summary["month_to_date"],
            "previous_month": summary["previous_month"],
            "change_percent": summary["change_percent"],
            "series": analytics.daily_series(db, account.id, days=60),
        },
        "services": summary["top_services"],
        "savings": analytics.savings_stats(db, account.id),
        "inventory": _inventory(db, account.id),
        "findings": _findings_breakdown(db, account.id),
        "forecast": {
            "annual_total": projection["annual_total"],
            "monthly_average": projection["monthly_average"],
            "trend": projection["trend"],
            "model": projection["model"],
            "next_months": projection["forecast"][:6],
        },
        "recent_activity": [audit_out(entry) for entry in recent],
    }


@router.get("/trend")
def trend(
    account_id: int | None = None,
    days: int = Query(60, ge=7, le=120),
    db: Session = Depends(get_db),
    _: User = Depends(require_viewer),
) -> dict:
    account = resolve_account(db, account_id)
    return {
        "days": days,
        "series": analytics.daily_series(db, account.id, days=days),
        "months": analytics.month_totals(db, account.id),
    }


@router.get("/services")
def services(
    account_id: int | None = None,
    days: int = Query(30, ge=1, le=120),
    db: Session = Depends(get_db),
    _: User = Depends(require_viewer),
) -> dict:
    account = resolve_account(db, account_id)
    return {"days": days, "services": analytics.service_breakdown(db, account.id, days=days)}


@router.get("/forecast")
def forecast_view(
    account_id: int | None = None,
    horizon: int = Query(12, ge=1, le=24),
    db: Session = Depends(get_db),
    _: User = Depends(require_viewer),
) -> dict:
    account = resolve_account(db, account_id)
    return forecast.forecast_account(db, account.id, horizon=horizon)


@router.get("/waste")
def waste_breakdown(
    account_id: int | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_viewer),
) -> dict:
    account = resolve_account(db, account_id)
    breakdown = _findings_breakdown(db, account.id)
    savings = analytics.savings_stats(db, account.id)
    return {**breakdown, "savings": savings}
