"""AI facade: try the LLM, validate, fall back to deterministic text."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from app.core.config import settings
from app.services.ai import heuristic
from app.services.ai.llm_client import LLMClient, LLMUnavailable
from app.services.ai.prompts import (
    SYSTEM_PROMPT,
    finding_prompt,
    report_prompt,
    spend_summary_prompt,
    spike_prompt,
)
from app.services.ai.validator import (
    validate_recommendation,
    validate_text_payload,
)

logger = logging.getLogger(__name__)


@dataclass
class AIResult:
    explanation: str
    impact: str
    steps: list[str] = field(default_factory=list)
    provider: str = "heuristic"
    model: str = ""
    ai_generated: bool = False
    validation_notes: list[str] = field(default_factory=list)


def _fallback(payload: dict[str, Any], notes: list[str] | None = None) -> AIResult:
    return AIResult(
        explanation=payload["explanation"],
        impact=payload["impact"],
        steps=payload.get("steps", []),
        provider="heuristic",
        model="rule-based",
        ai_generated=False,
        validation_notes=notes or [],
    )


def _generate(prompt: str, heuristic_payload: dict[str, Any]) -> AIResult:
    client = LLMClient()
    if not client.available:
        return _fallback(heuristic_payload)
    try:
        payload = client.complete_json(SYSTEM_PROMPT, prompt)
    except LLMUnavailable as exc:
        logger.info("LLM unavailable, using heuristic text: %s", exc)
        return _fallback(heuristic_payload, ["LLM unavailable; deterministic text used."])

    cleaned, notes = validate_text_payload(payload)
    if not cleaned:
        return _fallback(heuristic_payload, notes)
    return AIResult(
        explanation=cleaned["explanation"],
        impact=cleaned["impact"],
        steps=cleaned["steps"],
        provider=client.provider_name,
        model=settings.llm_model,
        ai_generated=True,
        validation_notes=notes,
    )


def explain_finding(finding: Any, resource: Any, plan: dict[str, Any]) -> AIResult:
    base = heuristic.explain_finding(finding, resource, plan)
    client = LLMClient()
    if not client.available:
        return _fallback(base)

    try:
        payload = client.complete_json(SYSTEM_PROMPT, finding_prompt(finding, resource, plan))
    except LLMUnavailable as exc:
        logger.info("LLM unavailable for finding %s: %s", finding.id, exc)
        return _fallback(base, ["LLM unavailable; deterministic text used."])

    cleaned, notes = validate_recommendation(
        payload,
        action_type=plan["action_type"],
        resource=resource,
        monthly_savings=plan["monthly_savings"],
    )
    if not cleaned:
        base_notes = notes + ["Validation failed; deterministic text used."]
        return _fallback(base, base_notes)

    return AIResult(
        explanation=cleaned["explanation"],
        impact=cleaned["impact"],
        steps=cleaned["steps"],
        provider=client.provider_name,
        model=settings.llm_model,
        ai_generated=True,
        validation_notes=notes,
    )


def spend_summary(summary: dict[str, Any]) -> AIResult:
    return _generate(spend_summary_prompt(summary), heuristic.spend_summary(summary))


def explain_spike(facts: dict[str, Any]) -> AIResult:
    return _generate(spike_prompt(facts), heuristic.explain_spike(facts))


def optimization_report(facts: dict[str, Any]) -> AIResult:
    return _generate(report_prompt(facts), heuristic.optimization_report(facts))
