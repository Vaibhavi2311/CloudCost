"""Platform metadata for the UI."""

from __future__ import annotations

from fastapi import APIRouter

from app import __version__
from app.core.config import settings
from app.services.waste import RULES
from app.services.ai.llm_client import LLMClient

router = APIRouter(tags=["system"])


@router.get("/meta")
def meta() -> dict:
    client = LLMClient()
    return {
        "name": settings.app_name,
        "version": __version__,
        "environment": settings.environment,
        "demo_mode": settings.demo_mode,
        "real_execution_allowed": settings.allow_real_execution,
        "max_single_action_savings": settings.max_single_action_savings,
        "thresholds": {
            "idle_cpu_percent": settings.idle_cpu_threshold,
            "oversized_p95_cpu_percent": settings.oversized_cpu_p95_threshold,
            "utilization_window_days": settings.utilization_window_days,
        },
        "ai": {
            "enabled": client.available,
            "provider": client.provider_name,
            "model": settings.llm_model if client.available else "rule-based",
        },
        "rules": [{"id": key, **value} for key, value in RULES.items()],
    }
