"""Seed demo users, a synthetic AWS account and its first scan.

Usage:
    python -m app.seed            # create what is missing and scan the demo account
    python -m app.seed --reset    # delete the SQLite development database first
"""

from __future__ import annotations

import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal, init_db
from app.models import AwsAccount, Recommendation, User
from app.services import audit, executor, scanner, workflow

SEED_USERS = [
    ("admin", settings.seed_admin_email, settings.seed_admin_password, "Platform Admin"),
    ("analyst", settings.seed_analyst_email, settings.seed_analyst_password, "Cost Analyst"),
    ("viewer", settings.seed_viewer_email, settings.seed_viewer_password, "Finance Viewer"),
]


def _ensure_user(db: Session, role: str, email: str, password: str, full_name: str) -> bool:
    if db.scalar(select(User).where(User.email == email)):
        return False
    db.add(User(email=email, full_name=full_name, role=role, password_hash=hash_password(password)))
    return True


def seed_demo_data(db: Session, with_scan: bool = True) -> bool:
    """Idempotent. Returns True when new rows were created."""
    created = False
    for role, email, password, name in SEED_USERS:
        created = _ensure_user(db, role, email, password, name) or created
    db.flush()

    account = db.scalar(select(AwsAccount).order_by(AwsAccount.id))
    if account is None:
        account = AwsAccount(
            name="Demo Production Account",
            aws_account_id="123456789012",
            region="us-east-1",
            connection_type="demo",
            is_demo=True,
            read_only=True,
            status="pending",
            status_message="Synthetic account. No AWS credentials are used.",
            created_by=settings.seed_admin_email,
        )
        db.add(account)
        created = True
    db.commit()

    if with_scan and account.last_scanned_at is None:
        scanner.scan_account(
            db, account, actor_email=settings.seed_admin_email, actor_role="admin"
        )
        _seed_history(db, account)
    return created


def _seed_history(db: Session, account: AwsAccount) -> None:
    """Approve and simulate one small cleanup so history and savings are not empty."""
    rec = db.scalar(
        select(Recommendation)
        .where(
            Recommendation.account_id == account.id,
            Recommendation.status == "pending_approval",
            Recommendation.action_type == "migrate_volume_type",
        )
        .order_by(Recommendation.estimated_monthly_savings.desc())
    )
    if rec is None:
        return
    workflow.decide(
        db,
        rec,
        decision="approve",
        actor_email=settings.seed_admin_email,
        actor_role="admin",
        reason="Seed example: low-risk volume migration approved.",
    )
    try:
        executor.execute_action(
            db,
            rec,
            actor_email=settings.seed_admin_email,
            actor_role="admin",
            dry_run=False,
            confirmation=None,
        )
    except executor.ExecutionError:
        db.rollback()


def main(reset: bool = False) -> None:
    if reset and settings.is_sqlite:
        from pathlib import Path

        path = settings.database_url.replace("sqlite:///", "")
        Path(path).unlink(missing_ok=True)
    init_db()
    db = SessionLocal()
    try:
        seed_demo_data(db, with_scan=True)
        users = db.scalar(select(User.email).limit(1))
        audit.log(db, action="system.seeded", actor_email="system", details={"first_user": users})
        db.commit()
        print("Seed complete.")
        print(f"  admin:   {settings.seed_admin_email} / {settings.seed_admin_password}")
        print(f"  analyst: {settings.seed_analyst_email} / {settings.seed_analyst_password}")
        print(f"  viewer:  {settings.seed_viewer_email} / {settings.seed_viewer_password}")
    finally:
        db.close()


if __name__ == "__main__":
    main(reset="--reset" in sys.argv)
