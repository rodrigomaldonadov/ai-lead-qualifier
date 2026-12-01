"""FastAPI entrypoint: ingest → score → enrich → persist → notify."""

from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, EmailStr, Field

from . import db
from .config import load
from .dashboard import DASHBOARD_HTML
from .llm import enrich
from .notify import notify_slack
from .scoring import classify, score_lead

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("lead-qualifier")


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = load()
    db.init(settings.database_path)
    log.info("database ready at %s (llm=%s)", settings.database_path, settings.llm_enabled)
    yield


app = FastAPI(
    title="AI Lead Qualifier",
    version="1.0.0",
    summary="Score inbound leads with a deterministic rule engine plus optional LLM enrichment.",
    lifespan=lifespan,
)


class LeadIn(BaseModel):
    name: str = Field(min_length=1, max_length=120, examples=["Laura Mendez"])
    email: EmailStr = Field(examples=["laura@northwind.io"])
    company: str | None = Field(default=None, max_length=160)
    message: str = Field(min_length=5, max_length=4000)
    source: str | None = Field(default=None, max_length=40, examples=["referral"])
    budget: float | None = Field(default=None, ge=0, examples=[8500])
    timeline_days: int | None = Field(default=None, ge=0, le=3650, examples=[21])


class LeadOut(BaseModel):
    id: str
    created_at: str
    name: str
    email: str
    company: str | None = None
    message: str
    source: str | None = None
    budget: float | None = None
    timeline_days: int | None = None
    score: int
    tier: Literal["hot", "warm", "cold"]
    intent: str
    summary: str | None = None
    next_action: str
    signals: list[dict]
    llm: dict


@app.post("/webhooks/lead", response_model=LeadOut, status_code=201, tags=["webhooks"])
async def ingest_lead(payload: LeadIn) -> LeadOut:
    settings = load()

    result = score_lead(
        message=payload.message,
        email=str(payload.email),
        company=payload.company,
        budget=payload.budget,
        timeline_days=payload.timeline_days,
        source=payload.source,
        hot_threshold=settings.hot_threshold,
        warm_threshold=settings.warm_threshold,
    )

    lead = {
        "id": uuid.uuid4().hex,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        **payload.model_dump(mode="json"),
        "signals": result.signals,
        "summary": None,
    }

    enrichment = await enrich(lead, settings)
    score = result.score
    intent = result.intent

    if enrichment:
        score = max(0, min(100, score + enrichment["adjustment"]))
        intent = enrichment.get("intent") or intent
        lead["summary"] = enrichment.get("summary")
        if enrichment["adjustment"]:
            result.signals.append(
                {
                    "name": "llm_adjustment",
                    "points": enrichment["adjustment"],
                    "detail": f"model: {enrichment['model']}",
                }
            )
    llm_meta = enrichment or {"mode": "heuristic", "model": None}

    tier, default_intent, next_action = classify(
        score, settings.hot_threshold, settings.warm_threshold
    )
    if not enrichment or not enrichment.get("intent"):
        intent = default_intent

    lead.update(
        score=score,
        tier=tier,
        intent=intent,
        next_action=next_action,
        llm=llm_meta,
    )

    stored = db.insert(settings.database_path, lead)
    log.info("lead %s scored %s (%s)", stored["id"], stored["score"], stored["tier"])
    await notify_slack(stored, settings.slack_webhook_url)
    return LeadOut(**stored)


@app.get("/leads", response_model=list[LeadOut], tags=["leads"])
def list_leads(
    tier: Literal["hot", "warm", "cold"] | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[LeadOut]:
    settings = load()
    rows = db.list_leads(settings.database_path, tier=tier, limit=limit, offset=offset)
    return [LeadOut(**row) for row in rows]


@app.get("/leads/{lead_id}", response_model=LeadOut, tags=["leads"])
def get_lead(lead_id: str) -> LeadOut:
    settings = load()
    lead = db.get(settings.database_path, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="lead not found")
    return LeadOut(**lead)


@app.get("/stats", tags=["leads"])
def get_stats() -> dict:
    settings = load()
    return db.stats(settings.database_path)


@app.get("/health", tags=["ops"])
def health() -> dict:
    settings = load()
    return {"status": "ok", "llm": settings.llm_enabled, "storage": "sqlite"}


@app.get("/dashboard", response_class=HTMLResponse, include_in_schema=False)
def dashboard() -> str:
    return DASHBOARD_HTML
