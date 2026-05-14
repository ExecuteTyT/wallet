# Hisab — Telegram Mini App for Personal Finance

Monorepo for the Hisab MVP — a personal finance tracker delivered as a Telegram Mini App with double-entry bookkeeping, ЮKassa webhook ingestion, and ПСБ statement import.

## Layout

```
backend/    FastAPI + SQLAlchemy 2.0 + Alembic + arq worker
frontend/   React 18 + Vite + TanStack Query + Telegram Mini Apps SDK
bot/        aiogram 3 (long polling)
docker/     Dockerfiles for each service
scripts/    Server bootstrap, deploy, backup
docs/       TZ, runbook, smoke tests
```

## Quick start (development)

Prereqs: Docker 26+, `uv` (Python deps), `pnpm` 9+ (Node deps), `caddy` (optional, only for HTTPS dev).

```bash
# 1. Bring up postgres + redis
cp .env.example .env
docker compose up -d postgres redis

# 2. Backend
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn hisab.main:app --reload

# 3. Frontend (in another shell)
cd frontend
pnpm install
pnpm dev

# 4. Bot (in another shell)
cd bot
uv sync
uv run python -m bot.main
```

The backend is at `http://localhost:8000`, the Mini App at `http://localhost:5173`. To open from real Telegram, expose the frontend via `ngrok` and update `BOT_TOKEN`/`MINIAPP_URL` in `.env`.

## Production deploy

See `docs/runbook.md`.

## Tech stack

Python 3.12 · FastAPI · SQLAlchemy 2.0 (async) · PostgreSQL 16 · Redis 7 · arq · React 18 · Vite · TypeScript · Tailwind · TanStack Query · aiogram 3 · Caddy · Docker
