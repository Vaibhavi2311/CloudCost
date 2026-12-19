"""Build recommendations from findings, with cost plan and AI text."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ActionRequest, AwsAccount, Finding, Recommendation, Resource
from app.services import pricing
from app.services.ai import engine
from app.services.ai.validator import validate_plan

PLAN_BY_RULE: dict[str, dict] = {
    "EBS_UNATTACHED": {
        "action_type": "snapshot_and_delete",
        "target_config": {"state": "deleted", "snapshot_retained": True},
        "steps": [
            "Take a final snapshot of the volume.",
            "Wait for the snapshot to reach completed state.",
            "Delete the unattached volume.",
            "Check the next bill to confirm the saving.",
        ],
        "risk": "low",
        "confidence": 0.94,
    },
    "EC2_STOPPED_WITH_DISK": {
        "action_type": "snapshot_and_delete",
        "target_config": {"state": "terminated", "snapshot_retained": True},
        "steps": [
            "Confirm the instance is not needed with the owner tag.",
            "Snapshot each attached volume.",
            "Delete the volumes and keep the snapshots.",
            "Terminate the stopped instance.",
        ],
        "risk": "medium",
        "confidence": 0.85,
    },
    "EBS_GP2_TO_GP3": {
        "action_type": "migrate_volume_type",
        "target_config": {"volume_type": "gp3"},
        "steps": [
            "Schedule the volume modification in a maintenance window.",
            "Modify the volume type from gp2 to gp3.",
            "Watch burst balance and latency for one day.",
        ],
        "risk": "low",
        "confidence": 0.9,
    },
    "EC2_IDLE": {
        "action_type": "stop",
        "target_config": {"state": "stopped"},
        "steps": [
            "Tell the owning team the instance is idle.",
            "Create an AMI or confirm the disk snapshot policy.",
            "Stop the instance and watch service health for 48 hours.",
            "Terminate it if nothing breaks.",
        ],
        "risk": "medium",
        "confidence": 0.88,
    },
    "EC2_OVERSIZED": {
        "action_type": "modify",
        "target_config": {"change": "downsize"},
        "steps": [
            "Stop the instance in a maintenance window.",
            "Change the instance type to the target size.",
            "Start it and compare latency and CPU for one hour.",
            "Roll back if error rate or latency grows.",
        ],
        "risk": "medium",
        "confidence": 0.82,
    },
    "EC2_OLD_GENERATION": {
        "action_type": "modify",
        "target_config": {"change": "modern_generation"},
        "steps": [
            "Create an AMI of the instance.",
            "Launch the current-generation target type from the AMI.",
            "Move traffic after a health check.",
            "Terminate the old instance after 24 hours.",
        ],
        "risk": "low",
        "confidence": 0.86,
    },
}


def _plan_for(finding: Finding, resource: Resource) -> dict:
    base = dict(PLAN_BY_RULE.get(finding.rule_id, PLAN_BY_RULE["EBS_GP2_TO_GP3"]))
    target = dict(base["target_config"])
    if finding.rule_id in {"EC2_OVERSIZED", "EC2_OLD_GENERATION"}:
        target = {"instance_type": finding.evidence.get("target_type")}
    monthly = Decimal(finding.monthly_waste or 0)
    plan = {
        "action_type": base["action_type"],
        "target_config": target,
        "steps": list(base["steps"]),
        "risk": base["risk"],
        "confidence": base["confidence"],
        "monthly_savings": float(monthly),
        "annual_savings": float(pricing.annualize(monthly)),
        "current_config": {
            "instance_type": resource.instance_type,
            "volume_type": resource.volume_type,
            "size_gb": resource.size_gb,
            "state": resource.state,
            "monthly_cost": float(resource.monthly_cost or 0),
        },
        "snapshot_first": base["action_type"] != "stop",
    }
    return plan


def _summary(finding: Finding, resource: Resource, plan: dict) -> str:
    if finding.rule_id == "EC2_OVERSIZED":
        return (
            f"Move {resource.name or resource.resource_id} from {resource.instance_type} to "
            f"{plan['target_config'].get('instance_type')} to match its measured load."
        )
    if finding.rule_id == "EC2_OLD_GENERATION":
        return (
            f"Replace {resource.instance_type} with {plan['target_config'].get('instance_type')} "
            f"at the same size for a lower hourly price."
        )
    if finding.rule_id == "EC2_IDLE":
        return f"Stop {resource.name or resource.resource_id}. Average CPU is {resource.cpu_avg:.1f}%."
    if finding.rule_id == "EBS_GP2_TO_GP3":
        return f"Change {resource.size_gb:.0f} GB from gp2 to gp3 at the same capacity."
    if finding.rule_id == "EBS_UNATTACHED":
        return f"Snapshot and delete the {resource.size_gb:.0f} GB unattached volume."
    return f"Snapshot and remove the disk of the stopped instance {resource.name or resource.resource_id}."


def build_for_finding(
    db: Session,
    account: AwsAccount,
    finding: Finding,
    requested_by: str = "system",
    use_ai: bool = True,
) -> Recommendation | None:
    resource = db.get(Resource, finding.resource_pk)
    if resource is None or finding.status != "open":
        return None

    existing = db.scalar(select(Recommendation).where(Recommendation.finding_id == finding.id))
    if existing and existing.status not in {"pending_approval", "superseded"}:
        return existing

    plan = _plan_for(finding, resource)
    plan_ok, plan_notes = validate_plan(plan, action_type=plan["action_type"], resource=resource)
    if not plan_ok:
        plan_notes.append("Recommendation held back for manual review.")

    ai = (
        engine.explain_finding(finding, resource, plan)
        if use_ai
        else engine.AIResult(
            explanation="", impact="", steps=plan["steps"], provider="deterministic", model="plan"
        )
    )
    steps = ai.steps or plan["steps"]
    monthly = Decimal(str(plan["monthly_savings"]))

    rec = existing or Recommendation(finding_id=finding.id, account_id=account.id)
    rec.action_type = plan["action_type"]
    rec.title = f"{finding.title}: {resource.name or resource.resource_id}"
    rec.summary = _summary(finding, resource, plan)
    rec.explanation = ai.explanation or finding.description
    rec.impact = ai.impact or f"Saves about ${monthly:,.2f} per month."
    rec.recommended_steps = steps
    rec.current_config = plan["current_config"]
    rec.recommended_config = plan["target_config"]
    rec.estimated_monthly_savings = monthly
    rec.estimated_annual_savings = pricing.annualize(monthly)
    rec.confidence = plan["confidence"]
    rec.risk = plan["risk"]
    rec.ai_generated = ai.ai_generated
    rec.ai_provider = ai.provider
    rec.ai_model = ai.model
    rec.validation_status = "validated" if plan_ok else "needs_review"
    rec.validation_notes = plan_notes + ai.validation_notes
    rec.status = "pending_approval" if plan_ok else "blocked"
    db.add(rec)
    db.flush()

    request = db.scalar(select(ActionRequest).where(ActionRequest.recommendation_id == rec.id))
    if request is None:
        db.add(
            ActionRequest(
                recommendation_id=rec.id,
                account_id=account.id,
                requested_by=requested_by,
                status="pending" if plan_ok else "blocked",
            )
        )
    db.flush()
    return rec


def build_for_account(db: Session, account: AwsAccount, requested_by: str = "system") -> int:
    findings = db.scalars(
        select(Finding).where(Finding.account_id == account.id, Finding.status == "open")
    ).all()
    count = 0
    for finding in findings:
        if build_for_finding(db, account, finding, requested_by=requested_by) is not None:
            count += 1
    return count
