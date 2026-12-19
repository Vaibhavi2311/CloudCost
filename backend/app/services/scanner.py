"""AWS scanning. Read-only in every path.

Two providers implement the same interface:
* DemoProvider: synthetic, deterministic, no AWS calls.
* Boto3Provider: real read-only Describe*/Get* calls.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import decrypt_secret
from app.models import AwsAccount, BillingRecord, Resource
from app.services import audit, demo_provider, pricing
from app.services.waste import sync_findings, detect_for_resource

logger = logging.getLogger(__name__)


@dataclass
class ScanPayload:
    ec2: list[dict[str, Any]] = field(default_factory=list)
    ebs: list[dict[str, Any]] = field(default_factory=list)
    billing: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class DemoProvider:
    name = "demo"

    def scan(self, account: AwsAccount) -> ScanPayload:
        resources = demo_provider.demo_resources()
        return ScanPayload(
            ec2=resources["ec2"],
            ebs=resources["ebs"],
            billing=demo_provider.demo_billing(days=120),
            warnings=["Demo mode: data is synthetic and no AWS API was called."],
        )


class Boto3Provider:
    """Read-only scanner. Uses AssumeRole when a role ARN is configured."""

    name = "boto3"

    def __init__(self, account: AwsAccount) -> None:
        self.account = account

    def _session(self):
        import boto3

        if self.account.connection_type == "role":
            if not self.account.role_arn:
                raise ValueError("Role ARN is missing for a role-based connection.")
            sts = boto3.client("sts")
            kwargs = {
                "RoleArn": self.account.role_arn,
                "RoleSessionName": "cloud-cost-intelligence-scan",
                "DurationSeconds": 3600,
            }
            if self.account.external_id:
                kwargs["ExternalId"] = self.account.external_id
            creds = sts.assume_role(**kwargs)["Credentials"]
            return boto3.Session(
                aws_access_key_id=creds["AccessKeyId"],
                aws_secret_access_key=creds["SecretAccessKey"],
                aws_session_token=creds["SessionToken"],
                region_name=self.account.region,
            )

        access_key = decrypt_secret(self.account.access_key_encrypted)
        secret_key = decrypt_secret(self.account.secret_key_encrypted)
        if not access_key or not secret_key:
            raise ValueError("Access keys are missing or cannot be decrypted.")
        return boto3.Session(
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=self.account.region,
        )

    def scan(self, account: AwsAccount) -> ScanPayload:
        session = self._session()
        regions = ["us-east-1"] if not account.region else [account.region]
        payload = ScanPayload()
        for region in regions:
            try:
                self._scan_region(session, region, payload)
            except Exception as exc:  # noqa: BLE001 - report, do not crash the whole scan
                logger.warning("Scan failed for %s: %s", region, exc)
                payload.warnings.append(f"{region}: {exc.__class__.__name__}: {exc}")
        try:
            payload.billing = self._billing(session)
        except Exception as exc:  # noqa: BLE001
            payload.warnings.append(f"Billing sync failed: {exc.__class__.__name__}: {exc}")
        return payload

    def _scan_region(self, session, region: str, payload: ScanPayload) -> None:
        ec2 = session.client("ec2", region_name=region)
        cloudwatch = session.client("cloudwatch", region_name=region)
        window_end = datetime.now(timezone.utc)
        window_start = window_end - timedelta(days=settings.utilization_window_days)

        volumes_by_instance: dict[str, list[dict[str, Any]]] = {}
        for page in ec2.get_paginator("describe_volumes").paginate():
            for volume in page["Volumes"]:
                attached = bool(volume.get("Attachments"))
                for attachment in volume.get("Attachments", []):
                    volumes_by_instance.setdefault(attachment["InstanceId"], []).append(
                        {
                            "volume_id": volume["VolumeId"],
                            "size_gb": volume["Size"],
                            "volume_type": volume["VolumeType"],
                        }
                    )
                payload.ebs.append(
                    {
                        "resource_id": volume["VolumeId"],
                        "name": _tag(volume.get("Tags"), "Name") or volume["VolumeId"],
                        "region": region,
                        "state": volume["State"],
                        "volume_type": volume["VolumeType"],
                        "size_gb": float(volume["Size"]),
                        "attached": attached,
                        "age_days": (window_end - volume["CreateTime"]).days,
                        "monthly_cost": pricing.monthly_volume_cost(
                            volume["Size"], volume["VolumeType"], region
                        ),
                        "tags": {t["Key"]: t["Value"] for t in volume.get("Tags", [])},
                        "spec": {"encrypted": volume.get("Encrypted", False), "iops": volume.get("Iops", 0)},
                    }
                )

        for page in ec2.get_paginator("describe_instances").paginate():
            for reservation in page["Reservations"]:
                for instance in reservation["Instances"]:
                    if instance["State"]["Name"] == "terminated":
                        continue
                    cpu_avg, cpu_p95 = self._cpu_stats(cloudwatch, instance["InstanceId"], window_start, window_end)
                    instance_type = instance["InstanceType"]
                    running = instance["State"]["Name"] == "running"
                    attached = volumes_by_instance.get(instance["InstanceId"], [])
                    payload.ec2.append(
                        {
                            "resource_id": instance["InstanceId"],
                            "name": _tag(instance.get("Tags"), "Name") or instance["InstanceId"],
                            "region": region,
                            "state": instance["State"]["Name"],
                            "instance_type": instance_type,
                            "cpu_avg": cpu_avg,
                            "cpu_p95": cpu_p95,
                            "network_gb": self._network_gb(cloudwatch, instance["InstanceId"], window_start, window_end),
                            "age_days": (window_end - instance["LaunchTime"]).days,
                            "monthly_cost": pricing.monthly_instance_cost(instance_type, region) if running else Decimal("0.00"),
                            "tags": {t["Key"]: t["Value"] for t in instance.get("Tags", [])},
                            "spec": {
                                "vpc_id": instance.get("VpcId"),
                                "subnet_id": instance.get("SubnetId"),
                                "attached_volumes": attached,
                                "attached_volume_monthly_cost": str(
                                    sum(
                                        (pricing.monthly_volume_cost(v["size_gb"], v["volume_type"], region) for v in attached),
                                        Decimal("0.00"),
                                    )
                                ),
                            },
                        }
                    )

    @staticmethod
    def _cpu_stats(cloudwatch, instance_id: str, start: datetime, end: datetime) -> tuple[float | None, float | None]:
        response = cloudwatch.get_metric_statistics(
            Namespace="AWS/EC2",
            MetricName="CPUUtilization",
            Dimensions=[{"Name": "InstanceId", "Value": instance_id}],
            StartTime=start,
            EndTime=end,
            Period=3600,
            Statistics=["Average"],
        )
        values = sorted(point["Average"] for point in response.get("Datapoints", []))
        if not values:
            return None, None
        index = max(0, min(len(values) - 1, int(round(0.95 * (len(values) - 1)))))
        return round(sum(values) / len(values), 2), round(values[index], 2)

    @staticmethod
    def _network_gb(cloudwatch, instance_id: str, start: datetime, end: datetime) -> float | None:
        response = cloudwatch.get_metric_statistics(
            Namespace="AWS/EC2",
            MetricName="NetworkIn",
            Dimensions=[{"Name": "InstanceId", "Value": instance_id}],
            StartTime=start,
            EndTime=end,
            Period=86400,
            Statistics=["Sum"],
        )
        total = sum(point["Sum"] for point in response.get("Datapoints", []))
        return round(total / (1024**3), 2) if total else 0.0

    @staticmethod
    def _billing(session) -> list[dict[str, Any]]:
        ce = session.client("ce", region_name="us-east-1")
        end = date.today() + timedelta(days=1)
        start = end - timedelta(days=120)
        records: list[dict[str, Any]] = []
        token: str | None = None
        while True:
            kwargs: dict[str, Any] = {
                "TimePeriod": {"Start": start.isoformat(), "End": end.isoformat()},
                "Granularity": "DAILY",
                "Metrics": ["UnblendedCost"],
                "GroupBy": [{"Type": "DIMENSION", "Key": "SERVICE"}],
            }
            if token:
                kwargs["NextPageToken"] = token
            response = ce.get_cost_and_usage(**kwargs)
            for result in response.get("ResultsByTime", []):
                usage_date = date.fromisoformat(result["TimePeriod"]["Start"])
                for group in result.get("Groups", []):
                    amount = Decimal(group["Metrics"]["UnblendedCost"]["Amount"])
                    records.append(
                        {
                            "usage_date": usage_date,
                            "service": group["Keys"][0],
                            "amount": round(amount, 2),
                            "usage_units": 0.0,
                            "usage_unit": group["Metrics"]["UnblendedCost"]["Unit"],
                            "synthetic": False,
                        }
                    )
            token = response.get("NextPageToken")
            if not token:
                break
        return records


def _tag(tags: list[dict[str, str]] | None, key: str) -> str | None:
    for tag in tags or []:
        if tag.get("Key") == key:
            return tag.get("Value")
    return None


def provider_for(account: AwsAccount):
    if account.is_demo or settings.demo_mode:
        return DemoProvider()
    return Boto3Provider(account)


def _upsert_resources(db: Session, account: AwsAccount, items: list[dict[str, Any]], resource_type: str) -> list[Resource]:
    now = datetime.now(timezone.utc)
    saved: list[Resource] = []
    for item in items:
        resource = db.scalar(
            select(Resource).where(
                Resource.account_id == account.id, Resource.resource_id == item["resource_id"]
            )
        )
        if resource is None:
            resource = Resource(account_id=account.id, resource_id=item["resource_id"], resource_type=resource_type)
            db.add(resource)
        resource.resource_type = resource_type
        resource.name = item.get("name") or item["resource_id"]
        resource.region = item.get("region", account.region)
        resource.state = item.get("state", "unknown")
        resource.instance_type = item.get("instance_type")
        resource.volume_type = item.get("volume_type")
        resource.size_gb = item.get("size_gb")
        resource.attached = bool(item.get("attached", True))
        resource.monthly_cost = item.get("monthly_cost") or Decimal("0.00")
        resource.cpu_avg = item.get("cpu_avg")
        resource.cpu_p95 = item.get("cpu_p95")
        resource.network_gb = item.get("network_gb")
        resource.age_days = int(item.get("age_days") or 0)
        resource.tags = item.get("tags") or {}
        resource.spec = item.get("spec") or {}
        resource.is_demo = account.is_demo
        resource.scanned_at = now
        saved.append(resource)
    db.flush()
    return saved


def _sync_billing(db: Session, account: AwsAccount, records: list[dict[str, Any]]) -> int:
    if not records:
        return 0
    db.execute(delete(BillingRecord).where(BillingRecord.account_id == account.id))
    for record in records:
        db.add(
            BillingRecord(
                account_id=account.id,
                usage_date=record["usage_date"],
                service=record["service"],
                amount=record["amount"],
                usage_units=record.get("usage_units", 0.0),
                usage_unit=record.get("usage_unit", "USD"),
                synthetic=record.get("synthetic", True),
            )
        )
    db.flush()
    return len(records)


def scan_account(
    db: Session,
    account: AwsAccount,
    *,
    actor_email: str = "system",
    actor_role: str = "system",
    ip_address: str = "",
    use_ai: bool = True,
) -> dict[str, Any]:
    from app.services import recommender

    provider = provider_for(account)
    try:
        payload = provider.scan(account)
    except Exception as exc:  # noqa: BLE001 - surface the reason to the operator
        account.status = "error"
        account.status_message = f"{exc.__class__.__name__}: {exc}"
        audit.log(
            db,
            action="scan.failed",
            actor_email=actor_email,
            actor_role=actor_role,
            entity_type="aws_account",
            entity_id=account.id,
            status="error",
            details={"error": account.status_message, "provider": provider.name},
            ip_address=ip_address,
        )
        db.commit()
        raise

    resources = _upsert_resources(db, account, payload.ec2, "ec2") + _upsert_resources(db, account, payload.ebs, "ebs")

    seen_ids = {item["resource_id"] for item in payload.ec2 + payload.ebs}
    for existing in db.scalars(select(Resource).where(Resource.account_id == account.id)).all():
        if existing.resource_id not in seen_ids:
            db.delete(existing)
    db.flush()

    created, resolved = sync_findings(db, account, resources)
    db.flush()
    recommendations = recommender.build_for_account(db, account, requested_by=actor_email)
    billing_rows = _sync_billing(db, account, payload.billing)

    account.status = "connected"
    account.status_message = "; ".join(payload.warnings[:2])
    account.last_scanned_at = datetime.now(timezone.utc)
    audit.log(
        db,
        action="scan.completed",
        actor_email=actor_email,
        actor_role=actor_role,
        entity_type="aws_account",
        entity_id=account.id,
        details={
            "provider": provider.name,
            "ec2": len(payload.ec2),
            "ebs": len(payload.ebs),
            "findings_created": created,
            "findings_resolved": resolved,
            "recommendations": recommendations,
            "billing_rows": billing_rows,
            "warnings": payload.warnings,
        },
        ip_address=ip_address,
    )
    db.commit()

    # keep detection and recommendation imports used by type checkers
    _ = detect_for_resource
    return {
        "account_id": account.id,
        "provider": provider.name,
        "ec2_scanned": len(payload.ec2),
        "ebs_scanned": len(payload.ebs),
        "findings_created": created,
        "findings_resolved": resolved,
        "recommendations": recommendations,
        "billing_rows": billing_rows,
        "warnings": payload.warnings,
        "scanned_at": account.last_scanned_at.isoformat() if account.last_scanned_at else None,
    }
