"""Guarded execution of approved actions.

Every call re-validates: approval state, actor role, resource existence, the rule
still matching, confirmation for deletes, savings cap and the global execution
switch. Demo accounts never call AWS; they simulate and update local state so the
dashboard shows the effect.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import decrypt_secret
from app.models import ActionRequest, AwsAccount, Finding, Recommendation, Resource
from app.services import audit, pricing
from app.services.waste import detect_for_resource

DELETE_ACTIONS = {"snapshot_and_delete"}
CONFIRMATION_PHRASE = "DELETE"


class ExecutionError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _revalidate(db: Session, rec: Recommendation, account: AwsAccount) -> tuple[Resource, Finding]:
    if rec.status != "approved":
        raise ExecutionError(f"Recommendation is '{rec.status}', not approved.", 409)

    request = db.query(ActionRequest).filter(ActionRequest.recommendation_id == rec.id).one_or_none()
    if request is None or request.decision != "approved" or request.status != "approved":
        raise ExecutionError("No approved action request exists for this recommendation.", 409)

    finding = db.get(Finding, rec.finding_id)
    resource = db.get(Resource, finding.resource_pk) if finding else None
    if finding is None or resource is None:
        raise ExecutionError("The finding or resource no longer exists.", 404)
    if finding.status != "open":
        raise ExecutionError("The finding is no longer open. Nothing to execute.", 409)

    current_rules = {waste.rule_id for waste in detect_for_resource(resource)}
    if finding.rule_id not in current_rules:
        finding.status = "resolved"
        rec.status = "superseded"
        request.status = "failed"
        request.result = {"error": "Rule no longer matches the resource at execution time."}
        db.commit()
        raise ExecutionError("The rule no longer matches this resource; the action was cancelled.", 409)

    savings = Decimal(rec.estimated_monthly_savings or 0)
    if savings > Decimal(str(settings.max_single_action_savings)):
        raise ExecutionError(
            f"Monthly savings ${savings:,.2f} exceed the single-action cap of "
            f"${settings.max_single_action_savings:,.2f}.",
            403,
        )
    return resource, finding


def _real_change(account: AwsAccount, rec: Recommendation, resource: Resource) -> dict[str, Any]:
    """Perform the real AWS change. Only reached when every guard has passed."""
    import boto3

    if account.connection_type == "role" and account.role_arn:
        sts = boto3.client("sts")
        kwargs = {
            "RoleArn": account.role_arn,
            "RoleSessionName": "cloud-cost-intelligence-execute",
            "DurationSeconds": 1800,
        }
        if account.external_id:
            kwargs["ExternalId"] = account.external_id
        creds = sts.assume_role(**kwargs)["Credentials"]
        session = boto3.Session(
            aws_access_key_id=creds["AccessKeyId"],
            aws_secret_access_key=creds["SecretAccessKey"],
            aws_session_token=creds["SessionToken"],
            region_name=resource.region,
        )
    else:
        session = boto3.Session(
            aws_access_key_id=decrypt_secret(account.access_key_encrypted),
            aws_secret_access_key=decrypt_secret(account.secret_key_encrypted),
            region_name=resource.region,
        )
    ec2 = session.client("ec2", region_name=resource.region)
    target = rec.recommended_config or {}

    if rec.action_type == "stop":
        ec2.stop_instances(InstanceIds=[resource.resource_id])
        return {"operation": "stop_instances", "instance_id": resource.resource_id}

    if rec.action_type == "modify":
        new_type = target.get("instance_type")
        if not new_type:
            raise ExecutionError("No target instance type on the recommendation.", 400)
        if resource.state == "running":
            ec2.stop_instances(InstanceIds=[resource.resource_id])
            waiter = ec2.Waiter("instance_stopped", {"Delay": 5, "MaxAttempts": 24})
            waiter.wait(InstanceIds=[resource.resource_id])
        ec2.modify_instance_attribute(
            InstanceId=resource.resource_id, InstanceType={"Value": new_type}
        )
        ec2.start_instances(InstanceIds=[resource.resource_id])
        return {"operation": "modify_instance_type", "instance_id": resource.resource_id, "new_type": new_type}

    if rec.action_type == "migrate_volume_type":
        new_volume_type = target.get("volume_type", "gp3")
        ec2.modify_volume(VolumeId=resource.resource_id, VolumeType=new_volume_type)
        return {"operation": "modify_volume", "volume_id": resource.resource_id, "volume_type": new_volume_type}

    if rec.action_type == "snapshot_and_delete":
        created: list[str] = []
        if resource.resource_type == "ebs":
            snapshot = ec2.create_snapshot(
                VolumeId=resource.resource_id,
                Description=f"cloud-cost-intelligence final snapshot {resource.resource_id}",
            )
            created.append(snapshot["SnapshotId"])
            ec2.delete_volume(VolumeId=resource.resource_id)
            return {"operation": "snapshot_and_delete_volume", "volume_id": resource.resource_id, "snapshots": created}
        # stopped EC2 instance with disks
        volumes = ec2.describe_volumes(
            Filters=[{"Name": "attachment.instance-id", "Values": [resource.resource_id]}]
        )["Volumes"]
        for volume in volumes:
            snapshot = ec2.create_snapshot(VolumeId=volume["VolumeId"], Description="pre-termination snapshot")
            created.append(snapshot["SnapshotId"])
        ec2.terminate_instances(InstanceIds=[resource.resource_id])
        return {"operation": "snapshot_and_terminate_instance", "instance_id": resource.resource_id, "snapshots": created}

    raise ExecutionError(f"Unsupported action type '{rec.action_type}'.", 400)


def _apply_local_effect(db: Session, rec: Recommendation, resource: Resource, finding: Finding, account: AwsAccount) -> None:
    """Keep the local inventory honest after a simulated or real change."""
    if rec.action_type == "stop":
        resource.state = "stopped"
        resource.monthly_cost = Decimal("0.00")
    elif rec.action_type == "modify":
        new_type = (rec.recommended_config or {}).get("instance_type")
        if new_type:
            resource.instance_type = new_type
            resource.monthly_cost = pricing.monthly_instance_cost(new_type, resource.region)
    elif rec.action_type == "migrate_volume_type":
        new_volume_type = (rec.recommended_config or {}).get("volume_type", "gp3")
        resource.volume_type = new_volume_type
        resource.monthly_cost = pricing.monthly_volume_cost(resource.size_gb or 0, new_volume_type, resource.region)
    else:
        resource.state = "deleted"
        resource.monthly_cost = Decimal("0.00")
    finding.status = "resolved"
    rec.status = "executed"
    rec.updated_at = _utcnow()
    db.flush()


def execute_action(
    db: Session,
    rec: Recommendation,
    *,
    actor_email: str,
    actor_role: str,
    dry_run: bool = True,
    confirmation: str | None = None,
    ip_address: str = "",
) -> dict[str, Any]:
    if actor_role != "admin":
        raise ExecutionError("Only an administrator can execute cleanup actions.", 403)

    account = db.get(AwsAccount, rec.account_id)
    if account is None:
        raise ExecutionError("Account not found.", 404)

    request = db.query(ActionRequest).filter(ActionRequest.recommendation_id == rec.id).one()
    resource, finding = _revalidate(db, rec, account)

    if rec.action_type in DELETE_ACTIONS and not dry_run and confirmation != CONFIRMATION_PHRASE:
        raise ExecutionError(
            f"Deleting resources needs the confirmation text '{CONFIRMATION_PHRASE}'.", 400
        )

    real_execution = (not dry_run) and (not account.is_demo) and (not settings.demo_mode)
    if real_execution:
        if not settings.allow_real_execution:
            raise ExecutionError(
                "Real AWS execution is disabled by configuration (ALLOW_REAL_EXECUTION=false).", 403
            )
        if account.read_only:
            raise ExecutionError("This account is marked read-only.", 403)

    preview = {
        "action_type": rec.action_type,
        "resource_id": resource.resource_id,
        "current_config": rec.current_config,
        "planned_config": rec.recommended_config,
        "monthly_savings": float(rec.estimated_monthly_savings or 0),
        "annual_savings": float(rec.estimated_annual_savings or 0),
        "will_take_snapshot": rec.action_type in DELETE_ACTIONS,
        "mode": "dry_run" if dry_run else ("real" if real_execution else "simulated"),
    }

    if dry_run:
        request.dry_run = True
        request.result = {"preview": preview}
        audit.log(
            db,
            action="action.dry_run",
            actor_email=actor_email,
            actor_role=actor_role,
            entity_type="recommendation",
            entity_id=rec.id,
            details=preview,
            ip_address=ip_address,
        )
        db.commit()
        return {"executed": False, "dry_run": True, "mode": "dry_run", "result": {"preview": preview}}

    try:
        if real_execution:
            details = _real_change(account, rec, resource)
        else:
            details = {
                "operation": f"simulated:{rec.action_type}",
                "resource_id": resource.resource_id,
                "note": "Demo/simulation mode: local state changed, AWS was not called.",
            }
            _apply_local_effect(db, rec, resource, finding, account)
    except ExecutionError:
        db.rollback()
        raise
    except Exception as exc:  # noqa: BLE001 - AWS failure must be visible and audited
        request.status = "failed"
        request.result = {"error": f"{exc.__class__.__name__}: {exc}"}
        request.executed_at = _utcnow()
        audit.log(
            db,
            action="action.failed",
            actor_email=actor_email,
            actor_role=actor_role,
            entity_type="recommendation",
            entity_id=rec.id,
            status="error",
            details={"error": str(exc), "resource_id": resource.resource_id},
            ip_address=ip_address,
        )
        db.commit()
        raise ExecutionError(f"AWS execution failed: {exc}", 502) from exc

    request.status = "executed"
    request.dry_run = False
    request.executed_at = _utcnow()
    request.executed_by = actor_email
    request.result = {**details, "monthly_savings": float(rec.estimated_monthly_savings or 0)}

    audit.log(
        db,
        action="action.executed",
        actor_email=actor_email,
        actor_role=actor_role,
        entity_type="recommendation",
        entity_id=rec.id,
        details={
            "mode": "real" if real_execution else "simulated",
            "resource_id": resource.resource_id,
            "action_type": rec.action_type,
            "result": details,
            "monthly_savings": float(rec.estimated_monthly_savings or 0),
        },
        ip_address=ip_address,
    )
    db.commit()
    return {
        "executed": True,
        "dry_run": False,
        "mode": "real" if real_execution else "simulated",
        "result": request.result,
    }
