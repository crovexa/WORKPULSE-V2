"""WorkPulse Telegram HOLDER bot (V2).

Companion to the purchase bot. The holder (the person who receives the money)
uses this to:
  /summary        -> revenue, MRR, pending/failed, orgs, employees, agents
  /payments       -> recent payments: who (org), how much, status, date
  /pending        -> payments awaiting confirmation
  /bill <id>      -> download the receipt/bill PDF for a payment
  /status         -> who you are signed in as

Auth: the holder signs in with their holder email + password (same account as
the web portal). The JWT stays in per-chat memory only; nothing is logged.

Uses a SEPARATE bot token (TELEGRAM_HOLDER_BOT_TOKEN) so it runs alongside the
purchase bot (TELEGRAM_BOT_TOKEN). Falls back to a DRY-RUN console mode when no
token is set. No card details/passwords are ever requested from employees here.
"""
import os
import json
import urllib.request

API_BASE = os.environ.get("API_BASE", "http://127.0.0.1:8000")
BOT_TOKEN = os.environ.get("TELEGRAM_HOLDER_BOT_TOKEN", "")

HELP = (
    "WorkPulse HOLDER bot — your money at a glance.\n\n"
    "/summary - revenue, MRR, pending/failed, fleet size\n"
    "/payments - recent payments (who paid, how much, status)\n"
    "/pending - payments awaiting confirmation\n"
    "/bill <id> - download a receipt/bill PDF\n"
    "/status - who you're signed in as\n"
    "/logout - sign out of this chat\n\n"
    "Sign in first: /login <email> <password>"
)

# per-chat state: token, email, role, stage
STATE: dict[int, dict] = {}


def _api(method: str, path: str, obj: dict | None = None,
         token: str = "") -> dict:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = json.dumps(obj).encode() if obj is not None else None
    req = urllib.request.Request(API_BASE + path, data=data, method=method,
                                 headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def _inr(n) -> str:
    try:
        return "₹" + f"{float(n):,.0f}"
    except Exception:
        return "₹0"


def _login(email: str, password: str) -> tuple[str, dict]:
    """Return (error_or_empty, token_dict)."""
    try:
        res = _api("POST", "/api/auth/login",
                   {"email": email, "password": password})
    except urllib.error.HTTPError as e:
        detail = "Invalid credentials"
        try:
            detail = json.loads(e.read().decode()).get("detail", detail)
        except Exception:
            pass
        return (detail, {})
    except Exception as e:
        return (f"Cannot reach the server ({e}). Try again shortly.", {})
    return ("", res)


def _fmt_payments(rows: list, limit: int = 10) -> str:
    if not rows:
        return "No payments yet."
    out = [f"Last {min(limit, len(rows))} payment(s):"]
    for p in rows[:limit]:
        who = f"org {p.get('organization_id')}"
        amt = _inr(p.get("amount"))
        ref = p.get("reference") or p.get("order_id") or "—"
        out.append(
            f"• #{p.get('payment_id')} · {who} · {amt} · "
            f"{p.get('status')} · {str(p.get('created_at'))[:10]}\n"
            f"   ref: {ref}"
        )
    return "\n".join(out)


def respond(chat_id: int, text: str) -> tuple[str, str]:
    """Return (reply_text, action).

    action: '' | 'bill:<id>'. Pure + testable without Telegram.
    """
    raw = (text or "").strip()
    t = raw.lower()
    st = STATE.setdefault(chat_id, {})

    # guided login: after /login with no args we ask for email then password
    if st.get("stage") == "await_email" and raw and not t.startswith("/"):
        st["email"] = raw
        st["stage"] = "await_password"
        return ("Got it. Now send your password (it is never stored or logged).",
                "")
    if st.get("stage") == "await_password" and raw and not t.startswith("/"):
        err, res = _login(st.get("email", ""), raw)
        st["stage"] = ""
        if err:
            return (f"Login failed: {err}\n\nTry /login <email> <password>.", "")
        st["token"] = res.get("access_token", "")
        st["role"] = res.get("role", "")
        return (f"✅ Signed in as {st.get('email')} (role: {st.get('role')}).\n\n"
                + HELP, "")

    if t in ("/start", "/help", "hi", "hello"):
        if not st.get("token"):
            return ("Welcome! Sign in with your holder account to see payments.\n\n"
                    "/login <email> <password>", "")
        return HELP, ""

    if t == "/login" or t.startswith("/login "):
        parts = raw.split()
        if len(parts) >= 3:
            err, res = _login(parts[1], parts[2])
            if err:
                return (f"Login failed: {err}", "")
            st["token"] = res.get("access_token", "")
            st["email"] = parts[1]
            st["role"] = res.get("role", "")
            st["stage"] = ""
            return (f"✅ Signed in as {st.get('email')} (role: {st.get('role')}).\n\n"
                    + HELP, "")
        st["stage"] = "await_email"
        return ("Send your holder email address, then your password on the next "
                "message.", "")

    if t == "/logout":
        st.clear()
        STATE[chat_id] = st
        return "Signed out of this chat.", ""

    # everything below needs auth
    token = st.get("token", "")
    if not token:
        return "Please sign in first: /login <email> <password>", ""

    if t == "/status":
        return (f"Signed in as {st.get('email')} (role: {st.get('role')}).", "")

    if t == "/summary":
        try:
            d = _api("GET", "/api/holder/dashboard", token=token)
        except Exception as e:
            return (f"Could not load summary ({e}). Try again shortly.", "")
        return (
            "📊 WorkPulse summary\n"
            f"Organizations: {d.get('organizations', 0)}\n"
            f"Employees: {d.get('employees', 0)}\n"
            f"Devices: {d.get('devices', 0)} "
            f"(online {d.get('devices_online', 0)})\n"
            f"Active subs: {d.get('active_subscriptions', 0)} · "
            f"Expired: {d.get('expired_subscriptions', 0)}\n"
            f"Monthly recurring: {_inr(d.get('mrr'))}\n"
            f"Total revenue: {_inr(d.get('revenue'))}\n"
            f"Payments — paid {d.get('payments_paid', 0)}, "
            f"pending {d.get('payments_pending', 0)}, "
            f"failed {d.get('payments_failed', 0)}\n"
            f"Agents online: {d.get('agents_online', 0)}"
            , "")

    if t == "/payments":
        try:
            rows = _api("GET", "/api/holder/payments", token=token)
        except Exception as e:
            return (f"Could not load payments ({e}). Try again shortly.", "")
        return (_fmt_payments(rows, 10) +
                "\n\nUse /bill <id> to download a receipt.", "")

    if t == "/pending":
        try:
            rows = _api("GET", "/api/holder/payments", token=token)
        except Exception as e:
            return (f"Could not load payments ({e}). Try again shortly.", "")
        pend = [p for p in rows if p.get("status") == "pending"]
        return (_fmt_payments(pend, 10) if pend else "No pending payments. ✅", "")

    if t.startswith("/bill"):
        parts = raw.split()
        if len(parts) < 2 or not parts[1].isdigit():
            return "Usage: /bill <payment_id>  (e.g. /bill 12)", ""
        return (f"Here is the bill for payment #{parts[1]}.", f"bill:{parts[1]}")

    return "I didn't understand. Try /help.", ""


def handle(text: str) -> str:                       # kept for dry-run / tests
    return respond(0, text)[0]


def run_stub():
    print("WorkPulse HOLDER bot - DRY RUN (no TELEGRAM_HOLDER_BOT_TOKEN set).")
    print("Try: /login holder@workpulse.com Holder@123  then /summary, /payments.\n")
    while True:
        try:
            msg = input("holder> ")
        except (EOFError, KeyboardInterrupt):
            print("\nbye")
            return
        reply, action = respond(0, msg)
        print("bot>", reply, (f"[{action}]" if action else ""), "\n")


def _download(url: str, dest: str) -> bool:
    try:
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=40) as r, open(dest, "wb") as f:
            f.write(r.read())
        return True
    except Exception:
        return False


def run_telegram():
    from telegram import Update
    from telegram.ext import (Application, CommandHandler, MessageHandler,
                              ContextTypes, filters)
    from telegram.request import HTTPXRequest

    async def on_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        chat = update.effective_chat.id
        reply, action = respond(chat, update.message.text or "")
        await update.message.reply_text(reply)

        if action.startswith("bill:"):
            pid = action.split(":", 1)[1]
            dest = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                f"bill_{pid}.pdf")
            if _download(f"{API_BASE}/api/payments/bill/{pid}", dest):
                with open(dest, "rb") as f:
                    await update.message.reply_document(
                        f, filename=f"WorkPulse_Bill_{pid}.pdf",
                        caption="Receipt / bill 🧾")
            else:
                await update.message.reply_text(
                    "Could not generate that bill. It may not be paid yet, or "
                    "the id is wrong.")

    request = HTTPXRequest(connect_timeout=30, read_timeout=60, write_timeout=60,
                           pool_timeout=30)
    app = (Application.builder().token(BOT_TOKEN).request(request)
           .get_updates_request(request).build())
    for cmd in ("start", "help", "login", "logout", "status", "summary",
                "payments", "pending", "bill"):
        app.add_handler(CommandHandler(cmd, on_text))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    print("WorkPulse HOLDER bot running (polling)...")
    app.run_polling()


if __name__ == "__main__":
    if BOT_TOKEN:
        run_telegram()
    else:
        run_stub()