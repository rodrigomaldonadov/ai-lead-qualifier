# AI Lead Qualifier

Inbound leads are cheap; **attention** is not. This service turns a raw form submission into a prioritized, actionable opportunity in under two seconds — with a deterministic rule engine first and an LLM only where it adds value.

Built for agencies, B2B SaaS and freelancers who receive more leads than they can read.

![Dashboard](docs/dashboard.png)

---

## What it does

```
POST /webhooks/lead
        │
        ▼
  normalize & validate  (pydantic)
        │
        ▼
  rule engine          budget, timeline, buying keywords,
        │              company domain, message depth, source
        ▼
  LLM enrichment       intent + summary + score adjustment
        │              (optional, degrades gracefully)
        ▼
  score 0-100 → tier   hot / warm / cold
        │
        ▼
  persist (SQLite)  →  notify (Slack)  →  dashboard
```

- **Deterministic scoring**: 8 weighted signals, fully unit-tested. No LLM required to run.
- **LLM as an enhancer, not a dependency**: if `OPENAI_API_KEY` is missing or the provider times out, the pipeline still returns a score. The response tells you which mode was used.
- **Human-in-the-loop**: every lead gets a `next_action` ("Call within 1h", "Add to nurture"). Nothing is auto-replied.
- **Idempotent ingestion**: `POST /webhooks/lead` accepts any form, CRM webhook or Zapier/n8n HTTP node.
- **Zero-config storage**: SQLite file, no external services.
- **Docker + CI** ready.

## Quickstart

```bash
git clone https://github.com/<you>/ai-lead-qualifier.git
cd ai-lead-qualifier

python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -e ".[dev]"
cp .env.example .env          # optional: add OPENAI_API_KEY / SLACK_WEBHOOK_URL

uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000/dashboard> for the UI, <http://127.0.0.1:8000/docs> for OpenAPI.

### Send a lead

```bash
curl -X POST http://127.0.0.1:8000/webhooks/lead \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Laura Mendez",
    "email": "laura@northwind.io",
    "company": "Northwind Logistics",
    "message": "We need to automate our quote process. We have a budget approved for this quarter and need an API integration with our ERP. Can you send a proposal and timeline?",
    "source": "referral",
    "budget": 8500,
    "timeline_days": 21
  }'
```

Response:

```json
{
  "id": "0f3c...",
  "score": 92,
  "tier": "hot",
  "intent": "ready_to_buy",
  "summary": "ERP quote-automation project with approved budget and a 3-week timeline.",
  "next_action": "Call within 1 hour. Send a scoped proposal the same day.",
  "signals": [
    { "name": "budget", "points": 30, "detail": "budget >= 5000" },
    { "name": "timeline", "points": 18, "detail": "<= 7-30 days" }
  ],
  "llm": { "mode": "enriched", "model": "gpt-4o-mini" }
}
```

## Scoring model

| Signal | Max points | Rationale |
|---|---|---|
| Budget disclosed | 30 | A stated budget is the strongest buying signal |
| Timeline | 18 | Urgency predicts close rate better than interest |
| Buying keywords | 20 | "proposal", "API", "deadline", "integration"... |
| Message depth | 8 | Vague one-liners rarely convert |
| Business domain | 8 | Free email domains correlate with low-ticket work |
| Source quality | 6 | Referral > organic > paid |
| LLM adjustment | ±10 | Intent nuance the rules cannot see |
| Negative keywords | −30 | "student", "homework", "for free"... |

Thresholds are configurable (`HOT_THRESHOLD`, `WARM_THRESHOLD`). Everything is capped to `0..100` and every point is returned as an auditable signal — no black-box score.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_PATH` | `data/leads.db` | SQLite location |
| `OPENAI_API_KEY` | – | Enables LLM enrichment |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | Any OpenAI-compatible endpoint (Groq, Ollama, OpenRouter, vLLM) |
| `OPENAI_MODEL` | `gpt-4o-mini` | Model name |
| `SLACK_WEBHOOK_URL` | – | Posts hot leads to Slack |
| `HOT_THRESHOLD` / `WARM_THRESHOLD` | `70` / `40` | Tier boundaries |

## API

| Method | Path | Description |
|---|---|---|
| `POST` | `/webhooks/lead` | Ingest and score a lead |
| `GET` | `/leads?tier=hot&limit=50` | List leads, newest first |
| `GET` | `/leads/{id}` | Single lead with full signal breakdown |
| `GET` | `/stats` | Counts by tier, average score, 24h volume |
| `GET` | `/dashboard` | HTML dashboard (no build step) |
| `GET` | `/health` | Liveness probe |

## Tests

```bash
pytest -q
```

15+ assertions covering scoring edge cases (empty message, free email, negative keywords, clamping) and the HTTP contract (`422` on invalid payload, `404` on unknown lead).

## Deploy

```bash
docker compose up --build
```

The image is ~120 MB, runs as a non-root user, and persists `data/` through a volume.

## Roadmap

- [ ] Deduplicate repeat submissions by email + domain
- [ ] Postgres adapter
- [ ] Webhook signing (HMAC) for public endpoints
- [ ] CSV export and HubSpot/Pipedrive push

## License

MIT — see [LICENSE](LICENSE).
