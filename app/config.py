"""Environment-driven settings. No config framework needed for a service this size."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_path: str
    openai_api_key: str | None
    openai_base_url: str
    openai_model: str
    slack_webhook_url: str | None
    hot_threshold: int
    warm_threshold: int

    @property
    def llm_enabled(self) -> bool:
        return bool(self.openai_api_key)


def load() -> Settings:
    """Read settings on every call so tests and containers can override env vars."""
    return Settings(
        database_path=os.getenv("DATABASE_PATH", "data/leads.db"),
        openai_api_key=os.getenv("OPENAI_API_KEY") or None,
        openai_base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/"),
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        slack_webhook_url=os.getenv("SLACK_WEBHOOK_URL") or None,
        hot_threshold=int(os.getenv("HOT_THRESHOLD", "70")),
        warm_threshold=int(os.getenv("WARM_THRESHOLD", "40")),
    )
