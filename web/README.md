# Blockmate web console

Next 16 console for the AIBrain Minecraft bot: landing page, ops dashboard
(`/dashboard`), session form (`/connect`) and the JSON API behind them.

## Run locally

```bash
cp env.example .env.local    # set AIBRAIN_WEB_TOKEN (openssl rand -hex 32)
# AIBRAIN_RCON_HOST/PORT/PASSWORD = the server the dashboard controls
AIBRAIN_ALLOW_PRIVATE_TARGETS=1 pnpm dev --port 3100
```

To open the console in a browser, put the same token in the "Control-Token"
field of the page — it is stored in `sessionStorage` for the tab only.

## Build / run production

```bash
pnpm build
AIBRAIN_RCON_HOST=127.0.0.1 AIBRAIN_RCON_PORT=25576 AIBRAIN_RCON_PASSWORD=… \
AIBRAIN_WEB_TOKEN=… PORT=3101 pnpm start
```

Docker: `docker compose up -d` (Traefik labels for `aibrain.kai.gg`,
health check on `/api/health`, `./data` is reserved for session audit files).

## API

| Route | Purpose | Auth |
|---|---|---|
| `GET /api/health` | liveness + config flags, no RCON | none |
| `GET /api/status` | bot state via RCON (dashboard, 3 s poll) | token |
| `POST /api/command` | whitelisted `aibrain` RCON command | token |
| `GET/POST/DELETE /api/session` | connect to a server, spawn/task/skill/remove | token |

Auth is `x-aibrain-token: <token>` or `Authorization: Bearer <token>`.
Wrong/missing → `401 unauthorized` (20 failures per minute → `429`).
No token configured on the server → `503 web_token_not_configured`; the API
never falls back to anonymous access (WEB-2).

The session form refuses hosts that resolve into private, loopback,
link-local or CGNAT ranges (`403 target_not_allowed`) unless
`AIBRAIN_ALLOW_PRIVATE_TARGETS=1` is set for local development.

## Tests

```bash
pnpm test     # vitest: auth gate, SSRF guard, session TTL
pnpm lint
```
