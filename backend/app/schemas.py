"""Request/response schemas (Pydantic v2)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Role = Literal["admin", "analyst", "viewer"]


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime | None = None
    last_login_at: datetime | None = None


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserOut


class UserCreate(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    full_name: str = Field(default="", max_length=120)
    password: str = Field(min_length=10, max_length=128)
    role: Role = "viewer"


class AccountCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    aws_account_id: str = Field(default="", max_length=32)
    region: str = Field(default="us-east-1", max_length=32)
    connection_type: Literal["demo", "role", "access_key"] = "demo"
    role_arn: str | None = Field(default=None, max_length=255)
    external_id: str | None = Field(default=None, max_length=128)
    access_key_id: str | None = Field(default=None, max_length=128)
    secret_access_key: str | None = Field(default=None, max_length=256)
    read_only: bool = True

    @model_validator(mode="after")
    def check_connection(self) -> "AccountCreate":
        if self.connection_type == "role":
            if not self.role_arn or not self.role_arn.startswith("arn:aws:iam::"):
                raise ValueError("A role ARN is required for a role-based connection.")
        if self.connection_type == "access_key":
            if not self.access_key_id or not self.secret_access_key:
                raise ValueError("Access key id and secret are required for a key-based connection.")
        if self.connection_type == "demo":
            self.read_only = True
        return self


class AccountOut(BaseModel):
    id: int
    name: str
    aws_account_id: str
    region: str
    connection_type: str
    role_arn: str | None
    is_demo: bool
    read_only: bool
    status: str
    status_message: str
    last_scanned_at: datetime | None
    credential_hint: str | None
    has_credentials: bool
    resource_count: int = 0
    created_at: datetime | None = None


class DecisionIn(BaseModel):
    reason: str = Field(default="", max_length=600)


class ExecuteIn(BaseModel):
    dry_run: bool = True
    confirmation: str | None = Field(default=None, max_length=32)


class ExecuteOut(BaseModel):
    executed: bool
    dry_run: bool
    mode: str | None = None
    result: dict[str, Any]


class ScanOut(BaseModel):
    account_id: int
    provider: str
    ec2_scanned: int
    ebs_scanned: int
    findings_created: int
    findings_resolved: int
    recommendations: int
    billing_rows: int
    warnings: list[str] = Field(default_factory=list)
    scanned_at: str | None = None


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=8)
    new_password: str = Field(min_length=10, max_length=128)
