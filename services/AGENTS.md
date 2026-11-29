# WorkPulse Agents (V2)

Three agent roles, all talking to the V2 backend. No agent is a website.

## 1. Endpoint agent — `services/endpoint-agent/endpoint_agent.py`
The employee-side bot (the "V1 HRAgent" role, rewritten for V2). Privacy-first:
records only the foreground app / browser tab + heartbeats. No keystrokes,
passwords, screenshots, camera, mic or GPS.

Capabilities:
- Posts activity to `/api/ingest/upload` (idempotent `eid`).
- Heartbeats to `/api/agents/{id}/heartbeat` with version + diagnostics.
- **Self-update**: every ~5 min calls `/api/releases/check`; if a newer signed
  release exists it downloads, verifies SHA-256, atomically swaps itself, and
  restarts. This is how bugs get fixed fleet-wide without re-deploying manually.
- **Mesh tasks**: drains `/api/agents/{id}/tasks` and acks results.

Env: `API_BASE`, `WP_ORG_ID`, `WP_INTERVAL`, `WP_HEARTBEAT`, `WP_AGENT_TOKEN`
(JWT for mesh/self-update), `WP_SELF_UPDATE=1`, `WP_AGENT_VERSION`.

## 2. Head agent (coordinator) — `services/head-agent/head_agent.py`
The "mesh brain". Polls all agent health, aggregates status, and auto-dispatches
`collect` diagnostics to unhealthy agents. Non-destructive (collect/restart only),
every dispatch audited.

Env: `API_BASE`, `HEAD_AGENT_TOKEN` (holder/hr JWT), `HEAD_AGENT_INTERVAL`.

## 3. HR console — `services/hr-console/hr_console.py`
The HR CMD app (replaces the old HR website). Live dashboard, worker detail,
alerts, audit, PDF reports. Run `python hr_console.py`.

## Publishing an update (auto bug-fix)
1. Build the new agent package, note its SHA-256.
2. `POST /api/releases/` (holder) with platform, version, object_key, sha256,
   min_compatible.
3. Agents pick it up on their next self-update check and restart into it.

## Mesh task dispatch
`POST /api/agents/{agent_id}/tasks` `{"action":"collect"|"restart"}` (holder/hr).
The agent drains it on its next loop and acks.

## Telegram bots (two, separate tokens)
- **Purchase bot** — `telegram-bot/bot.py` (env `TELEGRAM_BOT_TOKEN`). For HR /
  new customers: plans, quote, pay, then receives bill + WorkPulse kit.
- **Holder bot** — `telegram-bot/holder_bot.py` (env `TELEGRAM_HOLDER_BOT_TOKEN`).
  For the holder (who receives the money): sign in with holder email + password,
  then `/summary` (revenue/MRR/pending/failed/fleet), `/payments` (who paid, how
  much, status), `/pending`, `/bill <id>` (download receipt PDF). JWT stays in
  per-chat memory only. Falls back to a dry-run console when no token is set.

Run either with `python bot.py` / `python holder_bot.py` (polling) once its token
is set; `API_BASE` must point at the backend (default `http://127.0.0.1:8000`).