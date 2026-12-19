"""Validate AI text and plans against the resource and the price table."""

from __future__ import annotations

import re
from typing import Any

from app.services import pricing
from app.services.waste import ACTION_TYPES

MAX_EXPLANATION = 1400
MAX_IMPACT = 500
MAX_STEPS = 5
MAX_STEP_LEN = 240
FORBIDDEN_PATTERNS = [
    re.compile(r"<script", re.IGNORECASE),
    re.compile(r"aws_secret", re.IGNORECASE),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"-----BEGIN "),
]


def _clean_text(value: Any, limit: int) -> str | None:
    if not isinstance(value, str):
        return None
    text = re.sub(r"\s+", " ", value).strip()
    if not text:
        return None
    for pattern in FORBIDDEN_PATTERNS:
        if pattern.search(text):
            return None
    text = text.replace("`", "").replace("**", "").replace("#", "")
    return text[:limit]


def _numbers_in(text: str) -> list[float]:
    return [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*\.?\d*", text)]


def validate_text_payload(payload: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
    """Shared validation for explanation payloads that carry no action."""
    notes: list[str] = []
    explanation = _clean_text(payload.get("explanation"), MAX_EXPLANATION)
    impact = _clean_text(payload.get("impact"), MAX_IMPACT)
    raw_steps = payload.get("steps") or []
    steps: list[str] = []
    if isinstance(raw_steps, list):
        for item in raw_steps[:MAX_STEPS]:
            cleaned = _clean_text(item, MAX_STEP_LEN)
            if cleaned:
                steps.append(cleaned)
    if not explanation:
        notes.append("AI explanation missing or unsafe; heuristic text used instead.")
    if not impact:
        notes.append("AI impact missing or unsafe; heuristic text used instead.")
    if not steps:
        notes.append("AI steps missing or unsafe; heuristic steps used instead.")
    if notes:
        return None, notes
    return {"explanation": explanation, "impact": impact, "steps": steps}, notes


def validate_recommendation(
    payload: dict[str, Any],
    *,
    action_type: str,
    resource,
    monthly_savings: float,
) -> tuple[dict[str, Any] | None, list[str]]:
    """Check a full recommendation. Returns (clean_payload, notes); payload None = reject."""
    notes: list[str] = []
    cleaned, text_notes = validate_text_payload(payload)
    notes.extend(text_notes)

    if action_type not in ACTION_TYPES:
        notes.append(f"Unsupported action type '{action_type}'.")
        return None, notes

    if payload.get("action_type") and payload["action_type"] != action_type:
        notes.append("AI proposed a different action than the deterministic plan; plan kept.")

    target_type = payload.get("target_instance_type")
    if target_type is not None:
        if target_type not in pricing.INSTANCE_HOURLY:
            notes.append(f"Target instance type '{target_type}' is not in the price table.")
            return None, notes

    savings = float(monthly_savings or 0)
    if savings < 0:
        notes.append("Savings cannot be negative.")
        return None, notes
    resource_cost = float(resource.monthly_cost or 0)
    if resource.resource_type == "ec2" and resource.state == "stopped":
        resource_cost = float(resource.spec.get("attached_volume_monthly_cost", 0) or 0)
    if resource_cost > 0 and savings > resource_cost * 1.05 + 0.01:
        notes.append("Savings exceed the resource cost; request rejected.")
        return None, notes

    for text in _numbers_texts(cleaned):
        for value in _numbers_in(text):
            if value > 1_000_000:
                notes.append("AI text contains an unrealistic number; text rejected.")
                return None, notes

    if cleaned:
        foreign = _foreign_resource_ids(cleaned, keep=resource.resource_id)
        if foreign:
            notes.append("AI text referenced unknown resources; text rejected.")
            cleaned = None
    return cleaned, notes


def _numbers_texts(payload: dict[str, Any] | None) -> list[str]:
    if not payload:
        return []
    texts = [payload.get("explanation", ""), payload.get("impact", "")]
    texts.extend(payload.get("steps", []))
    return [t for t in texts if t]


def _foreign_resource_ids(payload: dict[str, Any], keep: str) -> list[str]:
    texts = _numbers_texts(payload)
    found: set[str] = set()
    for text in texts:
        found.update(re.findall(r"\b(?:i|vol|snap)-[0-9a-f]{6,}\b", text))
    return sorted(found - {keep})


def validate_plan(plan: dict[str, Any], *, action_type: str, resource) -> tuple[bool, list[str]]:
    """Validate the deterministic plan before it reaches the approval queue."""
    notes: list[str] = []
    if action_type not in ACTION_TYPES:
        notes.append("Unsupported action type.")
    config = plan.get("target_config") or {}
    if action_type == "modify" and config.get("instance_type") not in pricing.INSTANCE_HOURLY:
        notes.append("modify needs a target instance type from the price table.")
    if action_type == "migrate_volume_type" and config.get("volume_type") not in pricing.VOLUME_GB_MONTH:
        notes.append("migrate_volume_type needs a supported volume type.")
    if action_type == "stop" and resource.resource_type != "ec2":
        notes.append("stop only applies to EC2 instances.")
    if action_type == "snapshot_and_delete" and not plan.get("snapshot_first", False):
        notes.append("Delete actions must take a snapshot first.")
    if float(plan.get("monthly_savings", 0)) <= 0:
        notes.append("Monthly savings must be positive.")
    return (not notes), notes
