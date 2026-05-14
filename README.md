# Hisab — Telegram Mini App for personal finance

Personal finance tracker with double-entry bookkeeping, ЮKassa webhook
ingestion, ПСБ statement import, goals, and analytics. Single-user MVP.

## Layout

```
backend/    FastAPI + SQLAlchemy 2.0 + Alembic + arq worker
frontend/   React 18 + Vite + TanStack Query + Telegram Mini Apps SDK
bot/        aiogram 3 (long polling)
docker/     Dockerfiles for each service
scripts/    Server bootstrap, deploy, backup
docs/       TZ, runbook, smoke tests, DR
```

## Tech stack

Python 3.12 · FastAPI · SQLAlchemy 2.0 async · PostgreSQL 16 (RLS) ·
Redis 7 · arq · React 18 · Vite · TypeScript · Tailwind · TanStack Query ·
Recharts · aiogram 3 · Caddy · Docker

## Quick start (dev)

Prereqs: Docker 26+, `uv` (Python deps), `pnpm` 9+ (Node deps).

```bash
# 1. Bring up postgres + redis.
cp .env.example .env
docker compose up -d postgres redis

# 2. Backend.
cd backend
uv sync
uv run alembic upgrade head
APP_ENV=dev uv run uvicorn hisab.main:app --reload

# 3. Frontend (in another shell).
cd frontend
pnpm install
pnpm dev

# 4. Bot (in another shell).
cd bot
uv sync
uv run python -m bot.main
```

The API listens on `:8000`, the Mini App on `:5173`. To open inside real
Telegram, expose the frontend over HTTPS (e.g. `ngrok http 5173`) and
point BotFather's menu button at the ngrok URL.

## Tests

```bash
cd backend
INTEGRATION_ENC_KEY='base64:<32 bytes>' \
POSTGRES_DSN='postgresql+asyncpg://hisab:hisab_dev_password@localhost:5432/hisab' \
APP_ENV=test uv run pytest
```

52 integration + unit tests cover initData, RLS, ledger, transactions,
analytics, goals, ЮKassa webhook (mocked), import (CSV), reconcile, and
export.

## Features

- **Onboarding** — 4-step setup, picks defaults from §3.4.
- **Accounts** — list, detail with feed, create, archive, reconcile.
- **Transactions** — expense / income / transfer with the deferred ∑D = ∑C
  trigger, full filters, opaque cursor pagination, edit-by-recreate.
- **Goals** — envelope accounting, topup/withdraw, SVG progress ring with
  ETA based on 90-day rolling average inflow.
- **Dashboard + Analytics** — free money, save rate, expense-by-category
  pie, income-by-project pie, last-6-months bar, balance timeline line.
  Recharts is lazy-loaded so cold-start stays under §1.3 #1 budget.
- **ЮKassa webhook** — IP allowlist, Redis-SETNX idempotency, re-fetch
  payment for safety; arq cron catches up missed payments nightly.
- **Import** — CSV/PDF with column-mapping UI; dedupe on amount ± 0.01,
  date ± 1 day, normalized counterparty.
- **Reconcile** — snap to actual balance; delta absorbed as income/expense.
- **Export** — streamed ZIP with one CSV per aggregate.
- **AES-GCM-encrypted** integration creds (ЮKassa shop_id/secret).
- **RLS** on every user-owned table with `app.user_id` session var.

## Production

See [`docs/runbook.md`](docs/runbook.md) for the full deploy flow,
including:

- Hetzner host bootstrap (`scripts/server-bootstrap.sh`).
- Caddy + Let's Encrypt for `api.hisab.app` and `app.hisab.app`.
- BotFather setup + ЮKassa wiring.
- GHCR auth + `scripts/deploy.sh`.
- Daily encrypted backups via `age` + Backblaze B2 (`scripts/backup.sh`).

[`docs/dr.md`](docs/dr.md) — disaster recovery drill (do this monthly).

[`docs/smoke-test-final.md`](docs/smoke-test-final.md) — §1.3 acceptance
checklist for the final pass.

## Sentry

Backend Sentry initializes if `SENTRY_DSN_BACKEND` is set in the env;
otherwise it's a no-op. Frontend Sentry is stubbed — install
`@sentry/react` and uncomment the snippet in `frontend/src/lib/sentry.ts`
when ready to ship.
