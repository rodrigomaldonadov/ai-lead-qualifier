"""Optional LLM enrichment.

Every failure path returns None. The caller then keeps the deterministic score,
so a provider outage can never break lead ingestion.
"""

from __future__ import annotations

import json
import logging

import httpx

from .config import Settings

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """You qualify inbound sales leads. Return strict JSON with:
- "intent": one of "ready_to_buy", "evaluating", "researching", "not_a_fit"
- "summary": one sentence, max 140 characters
- "score_adjustment": integer from -10 to 10 (positive when the lead looks more
  serious than the raw budget/timeline suggest)
Judge only from the provided text. Never invent budget numbers."""


async def enrich(lead: dict, settings: Settings) -> dict | None:
    if not settings.llm_enabled:
        return None

    payload = {
        "model": settings.openai_model,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "message": lead["message"],
                        "budget": lead.get("budget"),
                        "timeline_days": lead.get("timeline_days"),
                        "source": lead.get("source"),
                    }
                ),
            },
        ],
    }

    try:
        async with httpx.AsyncClient(timeout=12) as client:
            response = await client.post(
                f"{settings.openai_base_url}/chat/completions",
                headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                json=payload,
            )
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
        data = json.loads(content)
        adjustment = max(-10, min(10, int(data.get("score_adjustment", 0))))
        intent = data.get("intent") if data.get("intent") in {
            "ready_to_buy", "evaluating", "researching", "not_a_fit"
        } else None
        return {
            "mode": "enriched",
            "model": settings.openai_model,
            "intent": intent,
            "summary": str(data.get("summary", ""))[:200] or None,
            "adjustment": adjustment,
        }
    except Exception as exc:  # noqa: BLE001 - degradation is the contract
        log.warning("LLM enrichment skipped: %s", exc)
        return None
