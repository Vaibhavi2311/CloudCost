"""Dict serialisers so the API shape is explicit and secrets never leak."""

from __future__ import annotations

from typing import Any

from app.models import ActionRequest, AuditLog, AwsAccount, Finding, Recommendation, Resource


def money(value: Any) -> float:
    return round(float(value or 0), 2)


def account_out(account: AwsAccount, resource_count: int = 0) -> dict[str, Any]:
    return {
        "id": account.id,
        "name": account.name,
        "aws_account_id": account.aws_account_id,
        "region": account.region,
        "connection_type": account.connection_type,
        "role_arn": account.role_arn,
        "external_id_configured": bool(account.external_id),
        "is_demo": account.is_demo,
        "read_only": account.read_only,
        "status": account.status,
        "status_message": account.status_message,
        "last_scanned_at": account.last_scanned_at.isoformat() if account.last_scanned_at else None,
        "credential_hint": account.credential_hint,
        "has_credentials": bool(account.access_key_encrypted or account.role_arn),
        "resource_count": resource_count,
        "created_at": account.created_at.isoformat() if account.created_at else None,
    }


def resource_out(resource: Resource) -> dict[str, Any]:
    return {
        "id": resource.id,
        "resource_id": resource.resource_id,
        "resource_type": resource.resource_type,
        "name": resource.name,
        "region": resource.region,
        "state": resource.state,
        "instance_type": resource.instance_type,
        "volume_type": resource.volume_type,
        "size_gb": resource.size_gb,
        "attached": resource.attached,
        "monthly_cost": money(resource.monthly_cost),
        "cpu_avg": resource.cpu_avg,
        "cpu_p95": resource.cpu_p95,
        "network_gb": resource.network_gb,
        "age_days": resource.age_days,
        "tags": resource.tags or {},
        "spec": resource.spec or {},
        "is_demo": resource.is_demo,
        "scanned_at": resource.scanned_at.isoformat() if resource.scanned_at else None,
    }


def finding_out(finding: Finding) -> dict[str, Any]:
    return {
        "id": finding.id,
        "account_id": finding.account_id,
        "resource_id": finding.resource_pk,
        "rule_id": finding.rule_id,
        "category": finding.category,
        "severity": finding.severity,
        "title": finding.title,
        "description": finding.description,
        "monthly_waste": money(finding.monthly_waste),
        "evidence": finding.evidence or {},
        "status": finding.status,
        "detected_at": finding.detected_at.isoformat() if finding.detected_at else None,
        "resource": resource_out(finding.resource) if finding.resource else None,
    }


def recommendation_out(rec: Recommendation) -> dict[str, Any]:
    finding = rec.finding
    return {
        "id": rec.id,
        "finding_id": rec.finding_id,
        "account_id": rec.account_id,
        "action_type": rec.action_type,
        "title": rec.title,
        "summary": rec.summary,
        "explanation": rec.explanation,
        "impact": rec.impact,
        "recommended_steps": rec.recommended_steps or [],
        "current_config": rec.current_config or {},
        "recommended_config": rec.recommended_config or {},
        "estimated_monthly_savings": money(rec.estimated_monthly_savings),
        "estimated_annual_savings": money(rec.estimated_annual_savings),
        "confidence": rec.confidence,
        "risk": rec.risk,
        "ai_generated": rec.ai_generated,
        "ai_provider": rec.ai_provider,
        "ai_model": rec.ai_model,
        "validation_status": rec.validation_status,
        "validation_notes": rec.validation_notes or [],
        "status": rec.status,
        "created_at": rec.created_at.isoformat() if rec.created_at else None,
        "rule_id": finding.rule_id if finding else "",
        "severity": finding.severity if finding else "",
        "evidence": finding.evidence if finding else {},
        "resource": resource_out(finding.resource) if finding and finding.resource else None,
    }


def action_request_out(request: ActionRequest) -> dict[str, Any]:
    rec = request.recommendation
    return {
        "id": request.id,
        "recommendation_id": request.recommendation_id,
        "account_id": request.account_id,
        "requested_by": request.requested_by,
        "requested_at": request.requested_at.isoformat() if request.requested_at else None,
        "decided_by": request.decided_by,
        "decided_at": request.decided_at.isoformat() if request.decided_at else None,
        "decision": request.decision,
        "decision_reason": request.decision_reason,
        "status": request.status,
        "dry_run": request.dry_run,
        "result": request.result or {},
        "executed_at": request.executed_at.isoformat() if request.executed_at else None,
        "executed_by": request.executed_by,
        "recommendation": recommendation_out(rec) if rec else None,
    }


def audit_out(entry: AuditLog) -> dict[str, Any]:
    return {
        "id": entry.id,
        "actor_email": entry.actor_email,
        "actor_role": entry.actor_role,
        "action": entry.action,
        "entity_type": entry.entity_type,
        "entity_id": entry.entity_id,
        "status": entry.status,
        "details": entry.details or {},
        "ip_address": entry.ip_address,
        "created_at": entry.created_at.isoformat() if entry.created_at else None,
    }
