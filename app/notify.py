"""Slack notification. Failures are logged, never raised: scoring must succeed."""

from __future__ import annotations

import logging

import httpx

log = logging.getLogger(__name__)

TIER_EMOJI = {"hot": ":fire:", "warm": ":large_yellow_circle:", "cold": ":snowflake:"}
TIER_COLOR = {"hot": "#e01e5a", "warm": "#ecb22e", "cold": "#36c5f0"}


async def notify_slack(lead: dict, webhook_url: str | None) -> None:
    if not webhook_url:
        return

    tier = lead["tier"]
    text = (
        f"{TIER_EMOJI.get(tier, '')} *{tier.upper()} lead* — score {lead['score']}\n"
        f"*{lead['name']}* ({lead['email']})\n"
        f"{lead.get('summary') or lead['message'][:180]}\n"
        f"Next: {lead['next_action']}"
    )
    payload = {
        "text": text,
        "attachments": [{"color": TIER_COLOR.get(tier, "#888"), "text": text}],
    }

    try:
        async with httpx.AsyncClient(timeout=8) as client:
            response = await client.post(webhook_url, json=payload)
            response.raise_for_status()
    except Exception as exc:  # noqa: BLE001
        log.warning("Slack notification failed: %s", exc)
