"""Deterministic narrative engine.

Used when no LLM key is configured, when the API fails, or when the LLM output
fails validation. It uses the same real numbers as the detection rules, so the
product is fully usable offline.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

TYPE_LABEL = {"ec2": "EC2 instance", "ebs": "EBS volume"}


def _money(value: Decimal | float | int | None) -> str:
    return f"${float(value or 0):,.2f}"


def _resource_label(resource: Any) -> str:
    kind = TYPE_LABEL.get(resource.resource_type, resource.resource_type.upper())
    return f"{kind} {resource.name or resource.resource_id} ({resource.resource_id}) in {resource.region}"


def explain_finding(finding: Any, resource: Any, plan: dict[str, Any]) -> dict[str, Any]:
    label = _resource_label(resource)
    savings = _money(finding.monthly_waste)
    steps = list(plan.get("steps") or [])
    rule = finding.rule_id

    if rule == "EBS_UNATTACHED":
        explanation = (
            f"{label} has no attachment and is not used by any instance. "
            f"It is {resource.size_gb:.0f} GB of {resource.volume_type} storage that still bills every hour. "
            f"The rule matched because the volume state is available with no attachment."
        )
        impact = f"Removing the volume saves about {savings} per month after taking one final snapshot."
    elif rule == "EBS_GP2_TO_GP3":
        explanation = (
            f"{label} uses gp2. gp3 gives the same baseline IOPS for a lower price per GB. "
            f"The rule compared the two prices for {resource.size_gb:.0f} GB in {resource.region}."
        )
        impact = f"Changing the volume type reduces spend by about {savings} per month with no downtime."
    elif rule == "EC2_IDLE":
        explanation = (
            f"{label} averaged {resource.cpu_avg:.1f}% CPU over the last {finding.evidence.get('window_days', 14)} days "
            f"and peaked at {resource.cpu_p95:.1f}%. "
            f"The rule marks instances below {finding.evidence.get('threshold', 5)}% average CPU as idle. "
            f"A running instance bills for compute even when it does no work."
        )
        impact = f"Stopping the instance saves about {savings} per month. The disk keeps billing separately."
    elif rule == "EC2_OVERSIZED":
        current = finding.evidence.get("current_type")
        target = finding.evidence.get("target_type")
        explanation = (
            f"{label} is {current} but its 95th percentile CPU is {resource.cpu_p95:.1f}%, "
            f"below the {finding.evidence.get('threshold', 25)}% limit. "
            f"The load fits a smaller size. The plan moves it to {target}."
        )
        impact = f"Downsizing from {current} to {target} saves about {savings} per month."
    elif rule == "EC2_STOPPED_WITH_DISK":
        volumes = finding.evidence.get("attached_volumes") or []
        explanation = (
            f"{label} is stopped, so you pay no compute for it. "
            f"However {len(volumes)} attached volume(s) still bill as storage. "
            f"Snapshotting and deleting them removes that charge."
        )
        impact = f"The remaining disk cost of about {savings} per month goes away after a snapshot."
    elif rule == "EC2_OLD_GENERATION":
        current = finding.evidence.get("current_type")
        target = finding.evidence.get("target_type")
        explanation = (
            f"{label} runs the previous-generation family {current}. "
            f"{target} offers better price per unit of performance at the same size. "
            f"The rule uses the platform price table for {resource.region}."
        )
        impact = f"Moving to {target} saves about {savings} per month at the same capacity."
    else:
        explanation = f"{label} matched rule {rule} and costs about {savings} per month more than needed."
        impact = f"Acting on the finding saves about {savings} per month."

    return {"explanation": explanation, "impact": impact, "steps": steps[:4]}


def spend_summary(summary: dict[str, Any]) -> dict[str, Any]:
    total = summary.get("month_to_date", 0)
    previous = summary.get("previous_month", 0)
    change = summary.get("change_percent", 0)
    top = summary.get("top_services", [])
    waste = summary.get("identified_monthly_waste", 0)
    top_text = ", ".join(f"{s['service']} ({_money(s['amount'])})" for s in top[:3]) or "no services yet"
    direction = "up" if change > 0 else "down"
    return {
        "explanation": (
            f"Month-to-date spend is {_money(total)}. "
            f"That is {abs(change):.1f}% {direction} from the previous month ({_money(previous)}). "
            f"Largest services: {top_text}. "
            f"Open recommendations identify {_money(waste)} of avoidable monthly cost."
        ),
        "impact": (
            f"Acting on every open recommendation would cut the monthly bill by roughly "
            f"{_money(waste)}, about {_money(float(waste) * 12)} per year."
        ),
        "steps": [
            "Review the open recommendations with the highest monthly savings.",
            "Approve the low-risk items: unattached volumes and gp2 migration.",
            "Schedule idle instance stops with the owning team.",
            "Re-scan after the changes to confirm the savings.",
        ],
    }


def explain_spike(facts: dict[str, Any]) -> dict[str, Any]:
    service = facts.get("service", "a service")
    change = facts.get("change_percent", 0)
    delta = _money(facts.get("delta", 0))
    window = facts.get("window", "the last 7 days")
    return {
        "explanation": (
            f"{service} rose {abs(change):.1f}% over {window}, an extra {delta}. "
            "The largest contributors in the same window are shown in the breakdown. "
            "Growth of this shape usually comes from storage left behind after a stopped workload, "
            "or from a new deployment that was not sized against the existing baseline."
        ),
        "impact": f"If the new level holds, the annual run rate rises by about {_money(float(facts.get('delta', 0)) * 12)}.",
        "steps": [
            "Check the cost breakdown for the service in the spike window.",
            "Look for resources launched in the same period.",
            "Confirm the change with the owning team before approving any cleanup.",
        ],
    }


def optimization_report(facts: dict[str, Any]) -> dict[str, Any]:
    monthly_waste = facts.get("monthly_waste", 0)
    count = facts.get("open_findings", 0)
    account = facts.get("account", "the account")
    top = facts.get("top_findings", [])
    lines = [
        f"{f['rule']}: {f['name']} saves {_money(f['monthly_savings'])} per month" for f in top[:4]
    ]
    return {
        "explanation": (
            f"{account} has {count} open optimization findings worth {_money(monthly_waste)} per month, "
            f"or {_money(float(monthly_waste) * 12)} per year. "
            "Each finding comes from a deterministic rule, and each action needs administrator approval."
        ),
        "impact": f"Full remediation lowers the annual bill by about {_money(float(monthly_waste) * 12)}.",
        "steps": lines or ["No open findings. Keep scanning on a schedule."],
    }
