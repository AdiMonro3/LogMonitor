# LogMonitor

A multi-tenant, AI-powered log monitoring platform — a compact "mini Datadog." Ship logs from any service, explore them in a real-time dashboard, search them in plain English, and let an LLM flag anomalies and page you on Slack before you notice.

> Built as a portfolio project to demonstrate production-shaped backend engineering (async APIs, multi-tenancy, rate limiting, vector search, background workers) and a polished React dashboard.

---

## Features

- **Multi-tenant by design** — every request is scoped to a tenant derived from a hashed API key; one tenant can never see another's data.
- **High-throughput ingestion** — single and batch log endpoints, rate-limited per API key via Redis (fails open if Redis is down).
- **Natural-language search** — ask *"500 errors from auth yesterday"*; Claude translates it to structured filters and pgvector ranks results by semantic similarity.
- **AI anomaly detection** — a background worker summarizes each service's recent logs and asks Claude (structured output) whether they're anomalous — one LLM call per service, not per log.
- **Slack alerting** — confirmed anomalies fan out to Slack, deduplicated per service via Redis so you're not paged twice for the same issue.
- **Real-time dashboard** — stat cards + charts (log volume, error rate, level distribution, top sources), time-range picker, live auto-refresh, pagination, and an anomaly detail view.
- **Graceful degradation** — runs with zero external services (SQLite, no Redis, no AI keys); every AI/infra feature is optional and no-ops when unconfigured.

---

## Tech stack

| Layer | Technology |
|---|---|
| **API** | FastAPI, async SQLAlchemy 2.0, Pydantic v2 |
| **Database** | PostgreSQL + [pgvector](https://github.com/pgvector/pgvector) (asyncpg); SQLite fallback for local/dev |
| **Cache / limits** | Redis (rate limiting + alert dedup) |
| **AI** | Anthropic Claude (anomaly detection + NL→filters), Voyage AI (embeddings) |
| **Background jobs** | APScheduler |
| **Frontend** | React 18, Vite, React Router, Recharts |
| **Tests** | Vitest + Testing Library (frontend) |
| **Infra** | Docker Compose (pgvector + Redis + API) |

---

## Architecture

```
                         ┌─────────────────────────────┐
   your services ──logs──▶  FastAPI  (multi-tenant API) │
                         │   routes → services → models │
                         └──────┬───────────────┬───────┘
                                │               │
                     ┌──────────▼──┐      ┌─────▼──────┐
                     │ Postgres +  │      │   Redis    │
                     │  pgvector   │      │ rate limit │
                     └──────┬──────┘      │  + dedup   │
                            │             └────────────┘
              ┌─────────────▼──────────────┐
              │ APScheduler anomaly worker │──▶ Claude ──▶ Slack alert
              └────────────────────────────┘

   React dashboard ──HTTP (X-API-Key)──▶ FastAPI
```

The backend is layered so each concern stays isolated: **routes** (HTTP) → **services** (business logic, own their transactions) → **models** (async SQLAlchemy). Domain errors raised by services are mapped to HTTP status codes centrally in `main.py`.

---

## Project structure

```
LogMonitor/
├── backend/
│   ├── app/
│   │   ├── main.py            # app wiring, CORS, error→HTTP mapping, lifespan
│   │   ├── routes/            # tenants, api_keys, ingest, logs, search, anomalies, alerts
│   │   ├── services/          # business logic (tenant, api_key, log, anomaly, alert, rate_limit)
│   │   ├── model/             # async SQLAlchemy tables
│   │   ├── schemas/           # Pydantic request/response models
│   │   ├── ai/                # Claude client, detector, NL search, Voyage embeddings
│   │   ├── workers/           # APScheduler + anomaly scan worker
│   │   ├── core/              # config (env), Redis client
│   │   └── db/                # async engine + session
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── pages/             # Dashboard, Logs, Search, Anomalies, Alerts, Settings, Connect
│   │   ├── components/        # ui + controls (charts, table, badges, pagination)
│   │   ├── lib/               # api client, auth, time/aggregation helpers, hooks
│   │   └── main.jsx           # router
│   └── package.json
├── docker-compose.yml
└── README.md
```

---

## Getting started

### Prerequisites
- Python 3.11+ and Node 18+
- (Optional) Docker, for the full Postgres + Redis stack

### 1. Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then edit as needed (see below)
uvicorn app.main:app --reload # → http://localhost:8000
```

Interactive API docs are auto-generated at **http://localhost:8000/docs**.

> With no `.env` changes it runs on a local SQLite file with all AI/Redis features gracefully disabled — enough to click through the whole UI.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev                   # → http://localhost:5173
```

Open http://localhost:5173, register a tenant (you'll get an API key once), and you're in. Use **Logs → Ingest → Seed demo data** to populate the dashboard instantly.

### Or: full stack with Docker

```bash
docker compose up            # Postgres+pgvector, Redis, and the API
```

---

## Configuration

All backend settings come from environment variables (see `backend/.env.example`). Everything except the app itself is optional:

| Variable | Purpose | Default |
|---|---|---|
| `DATABASE_URL` | Async SQLAlchemy URL (Postgres or SQLite) | local SQLite file |
| `REDIS_URL` | Enables rate limiting + alert dedup | unset (disabled) |
| `ANTHROPIC_API_KEY` | Enables anomaly detection + NL search understanding | unset (disabled) |
| `ANTHROPIC_MODEL` | Claude model id | `claude-sonnet-4-6` |
| `VOYAGE_AI_API` | Enables semantic (vector) search | unset (disabled) |
| `SLACK_WEBHOOK_URL` | Where anomaly alerts are posted | unset (disabled) |
| `RATE_LIMIT_MAX` / `RATE_LIMIT_WINDOW_SECONDS` | Ingestion limit per API key | 1000 / 60 |
| `CORS_ORIGINS` | Browser origins allowed to call the API | `localhost:5173` |

---

## API overview

Authenticate every request (except tenant registration) with `X-API-Key: <key>` or `Authorization: Bearer <key>`.

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/tenants` | Register a tenant → returns its first API key (shown once) |
| `GET` | `/tenants/me` | The tenant owning the current key |
| `POST` `GET` `DELETE` | `/api-keys` | Mint / list / revoke keys |
| `POST` | `/ingest`, `/ingest/batch` | Ship a log or a batch (rate limited) |
| `GET` | `/logs` | Filter by level/source/time, paginated |
| `POST` | `/search` | Natural-language search |
| `GET` | `/anomalies`, `/anomalies/{id}` | List / detail (with contributing logs + alerts) |
| `GET` | `/alerts` | Delivery log of dispatched alerts |
| `GET` | `/health`, `/check-db` | Liveness + DB connectivity |

Example:

```bash
# Register
curl -X POST localhost:8000/tenants -H 'Content-Type: application/json' \
  -d '{"name":"Acme Inc","slug":"acme"}'

# Ship a log (use the key from the response above)
curl -X POST localhost:8000/ingest -H "X-API-Key: lm_..." \
  -H 'Content-Type: application/json' \
  -d '{"timestamp":"2026-07-29T10:00:00Z","level":"ERROR","source":"auth","message":"token expired"}'
```

---

## Security notes

- API keys are stored **only as SHA-256 hashes** — the raw key is shown exactly once at creation and never recoverable.
- The tenant is always derived from the authenticating key, **never** trusted from the request body.
- Revocation is a soft flag (audit trail), and every query is filtered by `tenant_id`.

---

## Testing

```bash
cd frontend && npm test      # Vitest unit/component tests
```

---

## Roadmap

- [ ] Backend test suite (pytest + httpx)
- [ ] Alembic migrations (startup currently uses `create_all`)
- [ ] Alert retry worker for failed/pending deliveries
- [ ] Log detail view + saved searches
- [ ] Deploy (Railway / Render)

---

## License

MIT — portfolio / educational project.
