"""Deterministic lead scoring.

The rule engine is the backbone of the product: it is fast, free, auditable and
always available. The LLM can nudge the final score, never replace it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

BUYING_KEYWORDS: tuple[str, ...] = (
    "hire", "hiring", "quote", "quotation", "proposal", "budget", "deadline",
    "asap", "urgent", "contract", "integration", "api", "automation", "migrate",
    "migration", "mvp", "retainer", "scope", "rfp", "timeline",
)

NEGATIVE_KEYWORDS: tuple[str, ...] = (
    "homework", "student", "assignment", "university", "thesis", "for free",
    "free of charge", "no budget", "school project", "test task only",
)

FREE_EMAIL_DOMAINS: frozenset[str] = frozenset(
    {
        "gmail.com", "hotmail.com", "outlook.com", "yahoo.com", "icloud.com",
        "live.com", "aol.com", "proton.me", "protonmail.com", "mail.com",
        "gmx.com", "yandex.com",
    }
)

SOURCE_BONUS: dict[str, int] = {"referral": 6, "organic": 6, "partner": 6, "paid": 3}


@dataclass
class ScoreResult:
    score: int
    intent: str
    next_action: str
    signals: list[dict] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "score": self.score,
            "intent": self.intent,
            "next_action": self.next_action,
            "signals": self.signals,
        }


def _add(signals: list[dict], name: str, points: int, detail: str) -> int:
    if points:
        signals.append({"name": name, "points": points, "detail": detail})
    return points


def _budget_points(budget: float | None) -> tuple[int, str]:
    if not budget or budget <= 0:
        return 0, "no budget disclosed"
    if budget >= 5000:
        return 30, "budget >= 5000"
    if budget >= 2000:
        return 22, "budget >= 2000"
    if budget >= 500:
        return 14, "budget >= 500"
    return 6, "budget below 500"


def _timeline_points(days: int | None) -> tuple[int, str]:
    if days is None:
        return 0, "no timeline"
    if days <= 7:
        return 18, "delivery within a week"
    if days <= 30:
        return 12, "delivery within a month"
    if days <= 90:
        return 5, "delivery within a quarter"
    return 0, "timeline beyond a quarter"


def _keyword_points(text: str) -> tuple[int, list[str]]:
    hits = sorted({kw for kw in BUYING_KEYWORDS if re.search(rf"\b{re.escape(kw)}\b", text)})
    return min(len(hits) * 4, 20), hits


def classify(score: int, hot_threshold: int = 70, warm_threshold: int = 40) -> tuple[str, str, str]:
    """Map a 0-100 score to (tier, intent, next_action)."""
    if score >= hot_threshold:
        return (
            "hot",
            "ready_to_buy",
            "Call within 1 hour. Send a scoped proposal the same day.",
        )
    if score >= warm_threshold:
        return (
            "warm",
            "evaluating",
            "Reply within 4 hours with two qualifying questions and a price range.",
        )
    return ("cold", "researching", "Add to nurture sequence. Re-check in 2 weeks.")


def score_lead(
    *,
    message: str,
    email: str,
    company: str | None = None,
    budget: float | None = None,
    timeline_days: int | None = None,
    source: str | None = None,
    hot_threshold: int = 70,
    warm_threshold: int = 40,
) -> ScoreResult:
    text = message.lower()
    signals: list[dict] = []
    total = 0

    points, detail = _budget_points(budget)
    total += _add(signals, "budget", points, detail)

    points, detail = _timeline_points(timeline_days)
    total += _add(signals, "timeline", points, detail)

    points, hits = _keyword_points(text)
    total += _add(signals, "buying_keywords", points, ", ".join(hits) or "none detected")

    if len(message) >= 200:
        total += _add(signals, "message_depth", 8, "detailed brief")
    elif len(message) >= 80:
        total += _add(signals, "message_depth", 4, "some context provided")

    domain = email.rsplit("@", 1)[-1].lower()
    if domain and domain not in FREE_EMAIL_DOMAINS:
        total += _add(signals, "business_domain", 8, f"corporate domain {domain}")

    if company:
        total += _add(signals, "company_disclosed", 4, "company name provided")

    if source and source.lower() in SOURCE_BONUS:
        total += _add(signals, "source_quality", SOURCE_BONUS[source.lower()], f"source: {source}")

    negatives = sorted({kw for kw in NEGATIVE_KEYWORDS if kw in text})
    if negatives:
        total += _add(signals, "negative_intent", -30, ", ".join(negatives))

    score = max(0, min(100, total))
    _, intent, next_action = classify(score, hot_threshold, warm_threshold)
    return ScoreResult(score=score, intent=intent, next_action=next_action, signals=signals)
