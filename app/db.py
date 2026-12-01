"""SQLite persistence. One connection per request keeps the service thread-safe."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
    id           TEXT PRIMARY KEY,
    created_at   TEXT NOT NULL,
    name         TEXT NOT NULL,
    email        TEXT NOT NULL,
    company      TEXT,
    message      TEXT NOT NULL,
    source       TEXT,
    budget       REAL,
    timeline_days INTEGER,
    score        INTEGER NOT NULL,
    tier         TEXT NOT NULL,
    intent       TEXT,
    summary      TEXT,
    next_action  TEXT,
    signals      TEXT NOT NULL,
    llm          TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_leads_created ON leads(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_leads_tier ON leads(tier);
"""

COLUMNS = (
    "id", "created_at", "name", "email", "company", "message", "source",
    "budget", "timeline_days", "score", "tier", "intent", "summary",
    "next_action", "signals", "llm",
)


def connect(path: str) -> sqlite3.Connection:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init(path: str) -> None:
    with connect(path) as conn:
        conn.executescript(SCHEMA)


def insert(path: str, lead: dict) -> dict:
    payload = {key: lead.get(key) for key in COLUMNS}
    payload["signals"] = json.dumps(payload["signals"])
    payload["llm"] = json.dumps(payload["llm"])
    placeholders = ", ".join(f":{c}" for c in COLUMNS)
    with connect(path) as conn:
        conn.execute(
            f"INSERT INTO leads ({', '.join(COLUMNS)}) VALUES ({placeholders})", payload
        )
    return get(path, lead["id"])  # type: ignore[return-value]


def _row_to_dict(row: sqlite3.Row) -> dict:
    lead = dict(row)
    lead["signals"] = json.loads(lead["signals"])
    lead["llm"] = json.loads(lead["llm"])
    return lead


def get(path: str, lead_id: str) -> dict | None:
    with connect(path) as conn:
        row = conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()
    return _row_to_dict(row) if row else None


def list_leads(path: str, *, tier: str | None = None, limit: int = 50, offset: int = 0) -> list[dict]:
    query = "SELECT * FROM leads"
    params: list[object] = []
    if tier:
        query += " WHERE tier = ?"
        params.append(tier)
    query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])
    with connect(path) as conn:
        rows = conn.execute(query, params).fetchall()
    return [_row_to_dict(row) for row in rows]


def stats(path: str) -> dict:
    with connect(path) as conn:
        totals = dict(
            conn.execute("SELECT tier, COUNT(*) AS n FROM leads GROUP BY tier").fetchall()
        )
        avg_row = conn.execute("SELECT AVG(score) AS avg FROM leads").fetchone()
        last_24h = conn.execute(
            "SELECT COUNT(*) FROM leads WHERE created_at >= datetime('now', '-1 day')"
        ).fetchone()[0]
        total = conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
    return {
        "total": total,
        "hot": totals.get("hot", 0),
        "warm": totals.get("warm", 0),
        "cold": totals.get("cold", 0),
        "avg_score": round(avg_row["avg"] or 0, 1),
        "last_24h": last_24h,
    }
