"""AWS account connections and discovered resources."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, JSON, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base
from app.models.user import utcnow


class AwsAccount(Base):
    __tablename__ = "aws_accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    aws_account_id: Mapped[str] = mapped_column(String(32), default="")
    region: Mapped[str] = mapped_column(String(32), default="us-east-1")
    connection_type: Mapped[str] = mapped_column(String(20), default="demo")  # demo|role|access_key
    role_arn: Mapped[str | None] = mapped_column(String(255), nullable=True)
    external_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    access_key_encrypted: Mapped[str | None] = mapped_column(String(512), nullable=True)
    secret_key_encrypted: Mapped[str | None] = mapped_column(String(512), nullable=True)
    credential_hint: Mapped[str | None] = mapped_column(String(16), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)
    read_only: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|connected|error
    status_message: Mapped[str] = mapped_column(String(255), default="")
    last_scanned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_by: Mapped[str] = mapped_column(String(255), default="")


class Resource(Base):
    __tablename__ = "resources"
    __table_args__ = (UniqueConstraint("account_id", "resource_id", name="uq_resource_account_ext_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("aws_accounts.id", ondelete="CASCADE"), index=True)
    resource_id: Mapped[str] = mapped_column(String(128), index=True)
    resource_type: Mapped[str] = mapped_column(String(20))  # ec2|ebs
    name: Mapped[str] = mapped_column(String(160), default="")
    region: Mapped[str] = mapped_column(String(32))
    state: Mapped[str] = mapped_column(String(32))
    instance_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    volume_type: Mapped[str | None] = mapped_column(String(20), nullable=True)
    size_gb: Mapped[float | None] = mapped_column(Float, nullable=True)
    attached: Mapped[bool] = mapped_column(Boolean, default=True)
    monthly_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    cpu_avg: Mapped[float | None] = mapped_column(Float, nullable=True)
    cpu_p95: Mapped[float | None] = mapped_column(Float, nullable=True)
    network_gb: Mapped[float | None] = mapped_column(Float, nullable=True)
    age_days: Mapped[int] = mapped_column(default=0)
    tags: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    spec: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)
    scanned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
