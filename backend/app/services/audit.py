"""Append-only audit trail helper."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditLog


def log(
    db: Session,
    *,
    action: str,
    actor_email: str = "system",
    actor_role: str = "system",
    entity_type: str = "",
    entity_id: str | int = "",
    status: str = "success",
    details: dict[str, Any] | None = None,
    ip_address: str = "",
) -> AuditLog:
    entry = AuditLog(
        actor_email=actor_email,
        actor_role=actor_role,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        status=status,
        details=details or {},
        ip_address=ip_address,
    )
    db.add(entry)
    return entry
