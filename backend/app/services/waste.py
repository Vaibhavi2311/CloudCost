"""Deterministic waste detection.

Rules only read stored resource facts. No AI, no network, no guesses. Every
finding carries the evidence that produced it so a reviewer can check the maths.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import AwsAccount, Finding, Recommendation, Resource
from app.services import pricing

ACTION_TYPES = ("modify", "stop", "snapshot_and_delete", "migrate_volume_type")

RULES: dict[str, dict[str, str]] = {
    "EBS_UNATTACHED": {
        "category": "orphaned_storage",
        "title": "Unattached EBS volume",
        "description": "The volume is not attached to any instance. You pay for it every hour.",
    },
    "EBS_GP2_TO_GP3": {
        "category": "storage_optimization",
        "title": "Volume can move to gp3",
        "description": "gp3 gives the same or better baseline performance for about 20% less than gp2.",
    },
    "EC2_IDLE": {
        "category": "idle_compute",
        "title": "Idle EC2 instance",
        "description": "Average CPU stays near zero, so the instance is likely not doing useful work.",
    },
    "EC2_OVERSIZED": {
        "category": "oversized_compute",
        "title": "Oversized EC2 instance",
        "description": "P95 CPU is far below the provisioned capacity. A smaller size fits the load.",
    },
    "EC2_STOPPED_WITH_DISK": {
        "category": "idle_compute",
        "title": "Stopped instance keeps paying for disk",
        "description": "The instance is stopped but its EBS volumes still bill every hour.",
    },
    "EC2_OLD_GENERATION": {
        "category": "legacy_hardware",
        "title": "Previous-generation instance family",
        "description": "A current-generation family at the same size costs less per hour.",
    },
}


@dataclass
class DetectedWaste:
    rule_id: str
    category: str
    severity: str
    monthly_waste: Decimal
    action_type: str
    evidence: dict[str, Any] = field(default_factory=dict)
    target_config: dict[str, Any] = field(default_factory=dict)


def _severity(monthly: Decimal) -> str:
    if monthly >= Decimal("150"):
        return "high"
    if monthly >= Decimal("40"):
        return "medium"
    return "low"


def detect_for_resource(resource: Resource) -> list[DetectedWaste]:
    findings: list[DetectedWaste] = []
    cost = Decimal(resource.monthly_cost or 0)
    idle_cpu = settings.idle_cpu_threshold
    p95_limit = settings.oversized_cpu_p95_threshold

    if resource.resource_type == "ebs":
        size = resource.size_gb or 0
        if not resource.attached and resource.state == "available":
            findings.append(
                DetectedWaste(
                    rule_id="EBS_UNATTACHED",
                    category=RULES["EBS_UNATTACHED"]["category"],
                    severity=_severity(cost),
                    monthly_waste=cost,
                    action_type="snapshot_and_delete",
                    evidence={
                        "state": resource.state,
                        "attached": False,
                        "size_gb": size,
                        "volume_type": resource.volume_type,
                        "monthly_cost": float(cost),
                    },
                    target_config={"state": "deleted", "snapshot_retained": True},
                )
            )
        if resource.volume_type == "gp2":
            savings = pricing.volume_type_savings(size, "gp2", resource.region)
            if savings > 0:
                findings.append(
                    DetectedWaste(
                        rule_id="EBS_GP2_TO_GP3",
                        category=RULES["EBS_GP2_TO_GP3"]["category"],
                        severity=_severity(savings),
                        monthly_waste=savings,
                        action_type="migrate_volume_type",
                        evidence={
                            "current_type": "gp2",
                            "target_type": "gp3",
                            "size_gb": size,
                            "current_monthly_cost": float(cost),
                            "target_monthly_cost": float(pricing.monthly_volume_cost(size, "gp3", resource.region)),
                        },
                        target_config={"volume_type": "gp3"},
                    )
                )
        return findings

    if resource.resource_type != "ec2":
        return findings

    cpu_avg = resource.cpu_avg if resource.cpu_avg is not None else 100.0
    cpu_p95 = resource.cpu_p95 if resource.cpu_p95 is not None else 100.0

    if resource.state == "stopped":
        attached_cost = Decimal(str(resource.spec.get("attached_volume_monthly_cost", "0")))
        if attached_cost > 0:
            findings.append(
                DetectedWaste(
                    rule_id="EC2_STOPPED_WITH_DISK",
                    category=RULES["EC2_STOPPED_WITH_DISK"]["category"],
                    severity=_severity(attached_cost),
                    monthly_waste=attached_cost,
                    action_type="snapshot_and_delete",
                    evidence={
                        "state": resource.state,
                        "instance_type": resource.instance_type,
                        "attached_volumes": resource.spec.get("attached_volumes", []),
                        "attached_volume_monthly_cost": float(attached_cost),
                    },
                    target_config={"state": "terminated", "snapshot_retained": True},
                )
            )
        return findings

    if resource.state != "running":
        return findings

    if cpu_avg <= idle_cpu:
        findings.append(
            DetectedWaste(
                rule_id="EC2_IDLE",
                category=RULES["EC2_IDLE"]["category"],
                severity=_severity(cost),
                monthly_waste=cost,
                action_type="stop",
                evidence={
                    "cpu_avg": cpu_avg,
                    "cpu_p95": cpu_p95,
                    "threshold": idle_cpu,
                    "window_days": settings.utilization_window_days,
                    "network_gb": resource.network_gb,
                    "instance_type": resource.instance_type,
                    "monthly_cost": float(cost),
                },
                target_config={"state": "stopped"},
            )
        )
        return findings

    if cpu_p95 < p95_limit:
        target = pricing.downsize_target(resource.instance_type or "")
        if target:
            delta = pricing.monthly_cost_delta(resource.instance_type, target, resource.region)
            if delta > 0:
                findings.append(
                    DetectedWaste(
                        rule_id="EC2_OVERSIZED",
                        category=RULES["EC2_OVERSIZED"]["category"],
                        severity=_severity(delta),
                        monthly_waste=delta,
                        action_type="modify",
                        evidence={
                            "cpu_avg": cpu_avg,
                            "cpu_p95": cpu_p95,
                            "threshold": p95_limit,
                            "window_days": settings.utilization_window_days,
                            "current_type": resource.instance_type,
                            "target_type": target,
                            "current_monthly_cost": float(cost),
                            "target_monthly_cost": float(pricing.monthly_instance_cost(target, resource.region)),
                        },
                        target_config={"instance_type": target},
                    )
                )

    modern = pricing.modern_generation_target(resource.instance_type or "")
    if modern:
        delta = pricing.monthly_cost_delta(resource.instance_type, modern, resource.region)
        if delta > 0:
            findings.append(
                DetectedWaste(
                    rule_id="EC2_OLD_GENERATION",
                    category=RULES["EC2_OLD_GENERATION"]["category"],
                    severity=_severity(delta),
                    monthly_waste=delta,
                    action_type="modify",
                    evidence={
                        "current_type": resource.instance_type,
                        "target_type": modern,
                        "current_monthly_cost": float(cost),
                        "target_monthly_cost": float(pricing.monthly_instance_cost(modern, resource.region)),
                    },
                    target_config={"instance_type": modern},
                )
            )
    return findings


def sync_findings(db: Session, account: AwsAccount, resources: list[Resource]) -> tuple[int, int]:
    """Upsert findings for a scan. Returns (created, resolved)."""
    now = datetime.now(timezone.utc)
    existing = {
        (f.resource_pk, f.rule_id): f
        for f in db.scalars(select(Finding).where(Finding.account_id == account.id)).all()
    }
    seen: set[tuple[int, str]] = set()
    created = 0

    for resource in resources:
        for waste in detect_for_resource(resource):
            key = (resource.id, waste.rule_id)
            seen.add(key)
            finding = existing.get(key)
            rule = RULES[waste.rule_id]
            if finding is None:
                finding = Finding(
                    account_id=account.id,
                    resource_pk=resource.id,
                    rule_id=waste.rule_id,
                    category=waste.category,
                    severity=waste.severity,
                    title=rule["title"],
                    description=rule["description"],
                    monthly_waste=waste.monthly_waste,
                    evidence=waste.evidence,
                    status="open",
                    detected_at=now,
                )
                db.add(finding)
                created += 1
            else:
                finding.monthly_waste = waste.monthly_waste
                finding.evidence = waste.evidence
                finding.severity = waste.severity
                finding.status = "open"
                finding.detected_at = now

    resolved = 0
    for key, finding in existing.items():
        if key not in seen and finding.status == "open":
            finding.status = "resolved"
            resolved += 1
            linked = db.scalar(select(Recommendation).where(Recommendation.finding_id == finding.id))
            if linked and linked.status == "pending_approval":
                linked.status = "superseded"
    db.flush()
    return created, resolved
