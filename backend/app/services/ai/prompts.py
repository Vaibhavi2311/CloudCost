"""Prompt builders. Facts only: no credentials, no secrets, no free-form commands."""

from __future__ import annotations

from typing import Any

SYSTEM_PROMPT = (
    "You are a senior AWS FinOps engineer inside a cost optimization tool. "
    "You explain findings that other, deterministic code already detected. "
    "You must not invent resource ids, prices or actions. Use only the numbers given. "
    "You cannot execute anything and must not claim to. "
    "Reply with json only, in this shape: "
    '{"explanation": string, "impact": string, "steps": [string, ...]}. '
    "explanation: 2-4 short sentences on why the resource wastes money. "
    "impact: one sentence on the cost effect. steps: at most 4 short operational steps. "
    "Do not use markdown. Do not mention credentials."
)


def finding_prompt(finding: Any, resource: Any, plan: dict[str, Any]) -> str:
    facts = {
        "resource": {
            "id": resource.resource_id,
            "type": resource.resource_type,
            "name": resource.name,
            "region": resource.region,
            "state": resource.state,
            "instance_type": resource.instance_type,
            "volume_type": resource.volume_type,
            "size_gb": resource.size_gb,
            "monthly_cost_usd": float(resource.monthly_cost or 0),
            "cpu_avg_percent": resource.cpu_avg,
            "cpu_p95_percent": resource.cpu_p95,
            "age_days": resource.age_days,
            "tags": resource.tags,
        },
        "rule": {
            "id": finding.rule_id,
            "title": finding.title,
            "description": finding.description,
            "evidence": finding.evidence,
        },
        "deterministic_plan": plan,
    }
    return (
        "A deterministic rule matched this resource. Explain the waste and the plan. "
        "The plan and all numbers are fixed and must not be changed.\n"
        f"{facts}"
    )


def spend_summary_prompt(summary: dict[str, Any]) -> str:
    return (
        "Write a short spending summary for a cloud cost dashboard. "
        "Use only these facts. Reply as json with keys explanation, impact, steps.\n"
        f"{summary}"
    )


def spike_prompt(facts: dict[str, Any]) -> str:
    return (
        "Cloud spend rose in the given period. Explain likely causes from the facts only. "
        "Reply as json with keys explanation, impact, steps.\n"
        f"{facts}"
    )


def report_prompt(facts: dict[str, Any]) -> str:
    return (
        "Write an executive optimization report from these facts. "
        "Reply as json with keys explanation, impact, steps. "
        "steps must contain prioritized actions, each one line.\n"
        f"{facts}"
    )
