"""Small shared helpers for routers."""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AwsAccount, Recommendation


def resolve_account(db: Session, account_id: int | None) -> AwsAccount:
    if account_id is None:
        account = db.scalar(select(AwsAccount).order_by(AwsAccount.id))
    else:
        account = db.get(AwsAccount, account_id)
    if account is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "No AWS account is connected yet. Add one on the Accounts page.",
        )
    return account


def resolve_recommendation(db: Session, recommendation_id: int) -> Recommendation:
    rec = db.get(Recommendation, recommendation_id)
    if rec is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Recommendation not found.")
    return rec
