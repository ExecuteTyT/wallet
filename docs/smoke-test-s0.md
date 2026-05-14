# Sprint 0 smoke test

Goal: prove that a Telegram user opening the dev bot lands on the Mini App
and sees a greeting backed by an authenticated API call.

## Prerequisites

- A dev Telegram bot via BotFather. Save the token.
- `ngrok` (or any HTTPS tunnel) running on the frontend port:
  `ngrok http 5173 --host-header=rewrite`
- `.env` filled with:
  - `BOT_TOKEN` from BotFather
  - `MINIAPP_URL` = the ngrok HTTPS URL

## Steps

1. `docker compose up -d postgres redis`
2. In `backend/`:
   ```bash
   uv sync
   uv run uvicorn hisab.main:app --reload
   ```
   Verify `curl localhost:8000/health` → `{"status":"ok","version":"0.1.0"}`.
3. In `frontend/`:
   ```bash
   pnpm install
   pnpm dev
   ```
   Verify `curl https://<ngrok-id>.ngrok.io` returns the HTML shell.
4. In `bot/`:
   ```bash
   uv sync
   uv run python -m bot.main
   ```
   Bot starts polling.
5. In BotFather: `/setdomain` for the dev bot → the ngrok HTTPS host. `/setmenubutton` → the same URL.
6. Open the dev bot in Telegram, tap **Открыть Hisab**.

## Expected

- The Mini App loads inside Telegram (no browser frame).
- Theme colors match Telegram light/dark.
- A request to `GET /v1/auth/me` is sent with `Authorization: tma <initData>`.
- Currently `/auth/me` is not yet implemented — Sprint 1 finishes it. For
  Sprint 0 the acceptance is: the screen shows the **outside-Telegram fallback**
  when opened in a regular browser, and the network request fires (visible in
  Telegram WebApp DevTools) when opened from Telegram.

## Status

- [ ] dev bot created
- [ ] ngrok URL set in BotFather
- [ ] `/v1/health` returns 200
- [ ] Mini App loads in Telegram
- [ ] `Authorization: tma ...` request observed in network panel
