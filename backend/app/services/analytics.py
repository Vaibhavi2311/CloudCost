"""Spend analytics derived from billing records and findings."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import AwsAccount, BillingRecord, Finding, Recommendation


def _month_key(d: date) -> str:
    return d.strftime("%Y-%m")


def month_totals(db: Session, account_id: int) -> list[dict[str, Any]]:
    rows = db.execute(
        select(BillingRecord.usage_date, BillingRecord.amount).where(BillingRecord.account_id == account_id)
    ).all()
    buckets: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    for usage_date, amount in rows:
        buckets[_month_key(usage_date)] += Decimal(amount or 0)
    return [{"month": key, "amount": round(float(value), 2)} for key, value in sorted(buckets.items())]


def daily_series(db: Session, account_id: int, days: int = 60) -> list[dict[str, Any]]:
    cutoff = date.today() - timedelta(days=days)
    rows = db.execute(
        select(BillingRecord.usage_date, func.sum(BillingRecord.amount))
        .where(BillingRecord.account_id == account_id, BillingRecord.usage_date >= cutoff)
        .group_by(BillingRecord.usage_date)
        .order_by(BillingRecord.usage_date)
    ).all()
    return [{"date": str(day), "amount": round(float(total or 0), 2)} for day, total in rows]


def service_breakdown(db: Session, account_id: int, days: int = 30) -> list[dict[str, Any]]:
    cutoff = date.today() - timedelta(days=days)
    rows = db.execute(
        select(BillingRecord.service, func.sum(BillingRecord.amount))
        .where(BillingRecord.account_id == account_id, BillingRecord.usage_date >= cutoff)
        .group_by(BillingRecord.service)
        .order_by(func.sum(BillingRecord.amount).desc())
    ).all()
    total = sum(float(amount or 0) for _, amount in rows) or 1.0
    return [
        {
            "service": service,
            "amount": round(float(amount or 0), 2),
            "share": round(float(amount or 0) / total * 100, 1),
        }
        for service, amount in rows
    ]


def month_to_date(db: Session, account_id: int) -> float:
    today = date.today()
    start = today.replace(day=1)
    total = db.scalar(
        select(func.sum(BillingRecord.amount)).where(
            BillingRecord.account_id == account_id, BillingRecord.usage_date >= start
        )
    )
    return round(float(total or 0), 2)


def previous_month(db: Session, account_id: int) -> float:
    """Previous month, cut at the same day of the month as today.

    Comparing 9 days of this month with a full previous month exaggerates a drop,
    so the comparison window mirrors the elapsed part of the current month.
    """
    today = date.today()
    first_this = today.replace(day=1)
    previous_end = first_this - timedelta(days=1)
    previous_start = previous_end.replace(day=1)
    same_period_end = previous_start.replace(day=min(today.day, previous_end.day))
    total = db.scalar(
        select(func.sum(BillingRecord.amount)).where(
            BillingRecord.account_id == account_id,
            BillingRecord.usage_date >= previous_start,
            BillingRecord.usage_date <= same_period_end,
        )
    )
    return round(float(total or 0), 2)


def spend_summary(db: Session, account: AwsAccount) -> dict[str, Any]:
    mtd = month_to_date(db, account.id)
    previous = previous_month(db, account.id)
    change = round(((mtd - previous) / previous * 100) if previous else 0.0, 1)
    services = service_breakdown(db, account.id, days=30)
    waste = db.scalar(
        select(func.sum(Finding.monthly_waste)).where(
            Finding.account_id == account.id, Finding.status == "open"
        )
    )
    return {
        "account": account.name,
        "month_to_date": mtd,
        "previous_month": previous,
        "change_percent": change,
        "top_services": services[:5],
        "identified_monthly_waste": round(float(waste or 0), 2),
        "generated_on": str(date.today()),
    }


def detect_spike(db: Session, account_id: int, window_days: int = 7) -> dict[str, Any]:
    today = date.today()
    recent_start = today - timedelta(days=window_days - 1)
    previous_start = recent_start - timedelta(days=window_days)
    previous_end = recent_start - timedelta(days=1)

    recent = dict(
        db.execute(
            select(BillingRecord.service, func.sum(BillingRecord.amount))
            .where(BillingRecord.account_id == account_id, BillingRecord.usage_date >= recent_start)
            .group_by(BillingRecord.service)
        ).all()
    )
    previous = dict(
        db.execute(
            select(BillingRecord.service, func.sum(BillingRecord.amount))
            .where(
                BillingRecord.account_id == account_id,
                BillingRecord.usage_date >= previous_start,
                BillingRecord.usage_date <= previous_end,
            )
            .group_by(BillingRecord.service)
        ).all()
    )
    deltas: list[dict[str, Any]] = []
    for service, amount in recent.items():
        before = float(previous.get(service) or 0)
        after = float(amount or 0)
        delta = after - before
        change = (delta / before * 100) if before else 0.0
        deltas.append(
            {
                "service": service,
                "recent": round(after, 2),
                "previous": round(before, 2),
                "delta": round(delta, 2),
                "change_percent": round(change, 1),
            }
        )
    deltas.sort(key=lambda item: item["delta"], reverse=True)
    biggest = deltas[0] if deltas else {"service": "n/a", "delta": 0, "change_percent": 0, "recent": 0, "previous": 0}
    return {
        "window": f"the last {window_days} days",
        "window_days": window_days,
        "biggest": biggest,
        "services": deltas[:6],
        "total_delta": round(sum(item["delta"] for item in deltas), 2),
    }


def savings_stats(db: Session, account_id: int) -> dict[str, Any]:
    open_waste = db.scalar(
        select(func.sum(Finding.monthly_waste)).where(
            Finding.account_id == account_id, Finding.status == "open"
        )
    )
    pending = db.scalar(
        select(func.sum(Recommendation.estimated_monthly_savings)).where(
            Recommendation.account_id == account_id, Recommendation.status == "pending_approval"
        )
    )
    realized = db.scalar(
        select(func.sum(Recommendation.estimated_monthly_savings)).where(
            Recommendation.account_id == account_id, Recommendation.status == "executed"
        )
    )
    open_findings = db.scalar(
        select(func.count()).select_from(Finding).where(
            Finding.account_id == account_id, Finding.status == "open"
        )
    )
    return {
        "open_monthly_waste": round(float(open_waste or 0), 2),
        "pending_monthly_savings": round(float(pending or 0), 2),
        "realized_monthly_savings": round(float(realized or 0), 2),
        "open_findings": int(open_findings or 0),
        "annual_projection": round(float(realized or 0) * 12, 2),
    }
