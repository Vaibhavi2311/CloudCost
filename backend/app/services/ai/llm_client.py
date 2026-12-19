"""OpenAI-compatible chat completions client.

Works with OpenAI and with BytePlus ModelArk, which speaks the same API. No key
means no calls: the caller falls back to the heuristic engine.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class LLMUnavailable(RuntimeError):
    pass


class LLMClient:
    def __init__(self) -> None:
        self.provider = settings.llm_provider.lower()

    @property
    def available(self) -> bool:
        return settings.llm_enabled

    @property
    def provider_name(self) -> str:
        if not settings.llm_enabled:
            return "heuristic"
        if self.provider == "byteplus":
            return "byteplus"
        if self.provider == "openai":
            return "openai"
        return "openai-compatible"

    def complete_json(self, system: str, user: str) -> dict[str, Any]:
        if not settings.llm_enabled:
            raise LLMUnavailable("No LLM API key configured")
        url = settings.llm_base_url.rstrip("/") + "/chat/completions"
        payload = {
            "model": settings.llm_model,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        try:
            with httpx.Client(timeout=settings.llm_timeout_seconds) as client:
                response = client.post(
                    url,
                    json=payload,
                    headers={
                        "Authorization": f"Bearer {settings.llm_api_key}",
                        "Content-Type": "application/json",
                    },
                )
                response.raise_for_status()
                body = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("LLM request failed: %s", exc.__class__.__name__)
            raise LLMUnavailable(str(exc)) from exc

        content = body.get("choices", [{}])[0].get("message", {}).get("content", "")
        return _parse_json(content)


def _parse_json(content: str) -> dict[str, Any]:
    if not content or not isinstance(content, str):
        raise LLMUnavailable("Empty LLM response")
    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\n?", "", text)
        text = re.sub(r"\n?```$", "", text).strip()
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise LLMUnavailable("LLM response was not JSON")
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError as exc:
        raise LLMUnavailable("LLM returned invalid JSON") from exc
    if not isinstance(data, dict):
        raise LLMUnavailable("LLM returned a non-object payload")
    return data
