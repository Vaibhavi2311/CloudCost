"""Background tasks: scheduled scans and report builds."""

from __future__ import annotations

import logging

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import AwsAccount
from app.services import audit, reports, scanner
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="app.workers.tasks.scan_account")
def scan_account_task(account_id: int, actor_email: str = "scheduler") -> dict:
    db = SessionLocal()
    try:
        account = db.get(AwsAccount, account_id)
        if account is None:
            return {"error": "account not found", "account_id": account_id}
        return scanner.scan_account(db, account, actor_email=actor_email, actor_role="admin")
    finally:
        db.close()


@celery_app.task(name="app.workers.tasks.scan_all_accounts")
def scan_all_accounts() -> dict:
    db = SessionLocal()
    results: dict[str, object] = {}
    try:
        for account in db.scalars(select(AwsAccount)).all():
            try:
                results[account.name] = scanner.scan_account(db, account, actor_email="scheduler")
            except Exception as exc:  # noqa: BLE001
                logger.warning("Scheduled scan failed for %s: %s", account.name, exc)
                results[account.name] = {"error": str(exc)}
        audit.log(db, action="scan.scheduled", actor_email="scheduler", details={"accounts": len(results)})
        db.commit()
        return results
    finally:
        db.close()


@celery_app.task(name="app.workers.tasks.build_report")
def build_report_task(account_id: int, fmt: str = "pdf") -> dict:
    db = SessionLocal()
    try:
        account = db.get(AwsAccount, account_id)
        if account is None:
            return {"error": "account not found"}
        data = reports.build_report_data(db, account)
        payload = reports.to_pdf(data) if fmt == "pdf" else reports.to_csv(data)
        return {"account": account.name, "format": fmt, "bytes": len(payload)}
    finally:
        db.close()
