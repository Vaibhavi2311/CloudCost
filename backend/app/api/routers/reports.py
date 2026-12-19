"""CSV/PDF reports and the AI executive summary."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import client_ip, require_viewer
from app.api.utils import resolve_account
from app.db.session import get_db
from app.models import Finding, User
from app.services import audit, reports
from app.services.ai import engine

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/{account_id}/data")
def report_data(
    account_id: int, db: Session = Depends(get_db), _: User = Depends(require_viewer)
) -> dict:
    account = resolve_account(db, account_id)
    return reports.build_report_data(db, account)


@router.get("/{account_id}/csv")
def report_csv(account_id: int, db: Session = Depends(get_db), _: User = Depends(require_viewer)) -> Response:
    account = resolve_account(db, account_id)
    payload = reports.to_csv(reports.build_report_data(db, account))
    return Response(
        content=payload,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="cloud-cost-report-{account.id}.csv"'},
    )


@router.get("/{account_id}/pdf")
def report_pdf(account_id: int, db: Session = Depends(get_db), _: User = Depends(require_viewer)) -> Response:
    account = resolve_account(db, account_id)
    payload = reports.to_pdf(reports.build_report_data(db, account))
    return Response(
        content=payload,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="cloud-cost-report-{account.id}.pdf"'},
    )


@router.post("/{account_id}/narrative")
def report_narrative(
    account_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_viewer),
) -> dict:
    account = resolve_account(db, account_id)
    data = reports.build_report_data(db, account)
    waste = data["summary"]["identified_monthly_waste"]
    open_findings = int(db.scalar(select(func.count()).select_from(Finding).where(
        Finding.account_id == account.id, Finding.status == "open")) or 0)
    facts = {
        "account": account.name,
        "monthly_waste": waste,
        "open_findings": open_findings,
        "top_findings": [
            {
                "rule": row["rule"],
                "name": row["name"],
                "monthly_savings": row["monthly_savings"],
            }
            for row in data["findings"][:5]
        ],
    }
    result = engine.optimization_report(facts)
    audit.log(
        db,
        action="report.narrative",
        actor_email=user.email,
        actor_role=user.role,
        entity_type="aws_account",
        entity_id=account.id,
        details={"provider": result.provider, "ai_generated": result.ai_generated},
        ip_address=client_ip(request),
    )
    db.commit()
    return {
        "explanation": result.explanation,
        "impact": result.impact,
        "steps": result.steps,
        "provider": result.provider,
        "model": result.model,
        "ai_generated": result.ai_generated,
        "validation_notes": result.validation_notes,
    }
