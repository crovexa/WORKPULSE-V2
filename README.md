# WorkPulse V2

Transparent, secure, centrally managed **workforce activity & device administration
platform**. V2 adds the Holder control plane, multi-tenant backend, subscriptions,
agent health, and signed updates on top of the V1 foundation.

> **Privacy boundary:** WorkPulse is authorized and transparent. No keystrokes,
> passwords, clipboard, messages, screenshots, camera, microphone, GPS, private
> browsing capture, stealth persistence, anti-uninstall or permission bypass.

## Layout

```
apps/
  holder-portal/      React+TS Holder control plane (dashboard, payments, admins, storage, agents, settings)
  hr-dashboard/       React+TS HR dashboard (live activity, employees, reports)
services/
  api/                FastAPI backend (multi-tenant, JWT+ MFA, ingestion, billing, reports)
  head-agent/         Health coordinator (safe retries, non-destructive)
  telegram-bot/       Purchase bot (stub -> real token)
  payment-worker/     Webhook forwarder (stub -> real gateway)
  reporting-worker/   Scheduled PDF/Excel (placeholder)
  update-service/     Signed releases (placeholder)
database/             migrations / seeds / schema (SQLAlchemy models live in api)
docs/                 architecture / api / operations / privacy-security
work-V1/              original V1 (agent, admin CMD, server, android) - preserved
```

## Quick start (local dev)

### 1. Backend
```powershell
cd services/api
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy ..\..\..? # optional .env
python seed.py            # creates holder + demo org
python -m uvicorn app.main:app --reload
# API docs: http://127.0.0.1:8000/docs
```
Seeded logins: `holder@workpulse.com / Holder@123`, `hr@demo.com / Hr@123`.

### 2. Holder portal
```powershell
cd apps/holder-portal
npm install
npm run dev        # http://localhost:5173
```

### 3. HR dashboard
```powershell
cd apps/hr-dashboard
npm install
npm run dev        # http://localhost:5174
```

## Configuration
All secrets live in the backend env (`.env.example`). The database, payment
gateway, Telegram token and storage are **pluggable**:
- **DB:** SQLite locally; set `DATABASE_URL` to TiDB/MySQL for production (no code change).
- **Payments:** `PAYMENT_PROVIDER=stub` now; the owner's gateway plugs into
  `services/api/app/routers/payments.py` (`create_checkout` + `webhook`).
- **Telegram:** set `TELEGRAM_BOT_TOKEN` to run the real bot; otherwise dry-run.
- **Storage:** local now; set R2 keys for Cloudflare R2.

## Status (V2 core)
- [x] Multi-tenant FastAPI backend + SQLite/TiDB-ready models
- [x] Auth (JWT) + TOTP MFA + roles (holder/hr) + tenant isolation
- [x] Holder portal (dashboard, payments, admins, storage, agents, settings, themes)
- [x] HR dashboard (live devices, employees, PDF/Excel reports)
- [x] Idempotent ingestion (fixes V1 duplicate-data bug)
- [x] Subscription quotes + activation-after-verified-payment (stub gateway)
- [x] Head Agent / Telegram / payment worker (safe stubs)
- [ ] Real payment gateway, Telegram token, TiDB, R2, deployment (owner-provided last)
- [ ] Signed update service + reporting worker (next phase)

## V1 bug fixes carried in
- Agent no longer flashes a CMD window (hidden subprocess).
- Records carry an idempotency key; server dedups in all storage modes.