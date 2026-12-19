"""Login, profile and user administration."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import client_ip, require_admin, get_current_user
from app.api.serializers import audit_out
from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models import AuditLog, User
from app.schemas import LoginRequest, PasswordChange, TokenOut, UserCreate, UserOut
from app.services import audit

router = APIRouter(tags=["auth"])


@router.post("/auth/login", response_model=TokenOut)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)) -> TokenOut:
    user = db.scalar(select(User).where(User.email == payload.email.lower().strip()))
    ip = client_ip(request)
    if user is None or not verify_password(payload.password, user.password_hash):
        audit.log(
            db,
            action="auth.login_failed",
            actor_email=payload.email.lower().strip(),
            status="error",
            details={"reason": "invalid credentials"},
            ip_address=ip,
        )
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email or password is not correct.")
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This account is disabled.")

    user.last_login_at = datetime.now(timezone.utc)
    audit.log(
        db,
        action="auth.login",
        actor_email=user.email,
        actor_role=user.role,
        entity_type="user",
        entity_id=user.id,
        ip_address=ip,
    )
    db.commit()
    token = create_access_token(user.email, user.role)
    return TokenOut(
        access_token=token,
        expires_in_minutes=settings.access_token_expire_minutes,
        user=UserOut.model_validate(user),
    )


@router.get("/auth/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(user)


@router.get("/auth/users", response_model=list[UserOut])
def list_users(db: Session = Depends(get_db), _: User = Depends(require_admin)) -> list[UserOut]:
    users = db.scalars(select(User).order_by(User.created_at)).all()
    return [UserOut.model_validate(user) for user in users]


@router.post("/auth/users", response_model=UserOut, status_code=201)
def create_user(
    payload: UserCreate,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> UserOut:
    email = payload.email.lower().strip()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "A user with this email already exists.")
    user = User(
        email=email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        role=payload.role,
    )
    db.add(user)
    audit.log(
        db,
        action="user.created",
        actor_email=admin.email,
        actor_role=admin.role,
        entity_type="user",
        entity_id=email,
        details={"role": payload.role},
        ip_address=client_ip(request),
    )
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.post("/auth/change-password", status_code=204)
def change_password(
    payload: PasswordChange,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> None:
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is not correct.")
    user.password_hash = hash_password(payload.new_password)
    audit.log(
        db,
        action="user.password_changed",
        actor_email=user.email,
        actor_role=user.role,
        entity_type="user",
        entity_id=user.id,
        ip_address=client_ip(request),
    )
    db.commit()


@router.get("/auth/audit-login")
def login_history(
    limit: int = 30,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> list[dict]:
    entries = db.scalars(
        select(AuditLog).where(AuditLog.action.like("auth.%")).order_by(AuditLog.created_at.desc()).limit(limit)
    ).all()
    return [audit_out(entry) for entry in entries]
