"""AWS account connection and scanning."""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import client_ip, require_admin, require_operator, require_viewer
from app.api.serializers import account_out
from app.core.security import encrypt_secret, fingerprint
from app.db.session import get_db
from app.models import AwsAccount, Recommendation, Resource, User
from app.schemas import AccountCreate, ScanOut
from app.services import audit, scanner

router = APIRouter(prefix="/accounts", tags=["accounts"])


def _resource_count(db: Session, account_id: int) -> int:
    return int(db.scalar(select(func.count()).select_from(Resource).where(Resource.account_id == account_id)) or 0)


def _get_account(db: Session, account_id: int) -> AwsAccount:
    account = db.get(AwsAccount, account_id)
    if account is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Account not found.")
    return account


@router.get("")
def list_accounts(db: Session = Depends(get_db), _: User = Depends(require_viewer)) -> list[dict]:
    accounts = db.scalars(select(AwsAccount).order_by(AwsAccount.id)).all()
    return [account_out(account, _resource_count(db, account.id)) for account in accounts]


@router.post("", status_code=201)
def create_account(
    payload: AccountCreate,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    is_demo = payload.connection_type == "demo"
    account = AwsAccount(
        name=payload.name,
        aws_account_id=payload.aws_account_id or ("000000000000" if is_demo else ""),
        region=payload.region,
        connection_type=payload.connection_type,
        role_arn=payload.role_arn,
        external_id=payload.external_id,
        is_demo=is_demo,
        read_only=True if is_demo else payload.read_only,
        status="pending",
        created_by=admin.email,
    )
    if payload.connection_type == "access_key":
        account.access_key_encrypted = encrypt_secret(payload.access_key_id or "")
        account.secret_key_encrypted = encrypt_secret(payload.secret_access_key or "")
        account.credential_hint = fingerprint(payload.access_key_id)
    db.add(account)
    db.flush()
    audit.log(
        db,
        action="account.created",
        actor_email=admin.email,
        actor_role=admin.role,
        entity_type="aws_account",
        entity_id=account.id,
        details={"name": account.name, "connection_type": account.connection_type, "region": account.region},
        ip_address=client_ip(request),
    )
    db.commit()
    return account_out(account)


@router.get("/{account_id}")
def get_account(
    account_id: int, db: Session = Depends(get_db), _: User = Depends(require_viewer)
) -> dict:
    account = _get_account(db, account_id)
    return account_out(account, _resource_count(db, account.id))


@router.delete("/{account_id}", status_code=204)
def delete_account(
    account_id: int,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> None:
    account = _get_account(db, account_id)
    audit.log(
        db,
        action="account.deleted",
        actor_email=admin.email,
        actor_role=admin.role,
        entity_type="aws_account",
        entity_id=account.id,
        details={"name": account.name, "connection_type": account.connection_type},
        ip_address=client_ip(request),
    )
    db.delete(account)
    db.commit()


@router.post("/{account_id}/scan", response_model=ScanOut)
def scan_now(
    account_id: int,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(require_operator),
) -> ScanOut:
    """Run a read-only scan. Demo scans run inline; real scans also run inline here
    because the platform keeps one request in flight per account."""
    account = _get_account(db, account_id)
    try:
        result = scanner.scan_account(
            db,
            account,
            actor_email=user.email,
            actor_role=user.role,
            ip_address=client_ip(request),
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"Scan failed: {exc}") from exc
    return ScanOut(**result)


@router.get("/{account_id}/summary")
def account_summary(
    account_id: int, db: Session = Depends(get_db), _: User = Depends(require_viewer)
) -> dict:
    account = _get_account(db, account_id)
    ec2 = int(db.scalar(select(func.count()).select_from(Resource).where(
        Resource.account_id == account.id, Resource.resource_type == "ec2")) or 0)
    ebs = int(db.scalar(select(func.count()).select_from(Resource).where(
        Resource.account_id == account.id, Resource.resource_type == "ebs")) or 0)
    pending = int(db.scalar(select(func.count()).select_from(Recommendation).where(
        Recommendation.account_id == account.id, Recommendation.status == "pending_approval")) or 0)
    return {
        "account": account_out(account, ec2 + ebs),
        "ec2_count": ec2,
        "ebs_count": ebs,
        "pending_approvals": pending,
    }
