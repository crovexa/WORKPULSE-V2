"""WorkPulse Telegram purchase bot (V2).

Flow:
  /start -> greeting (new vs existing) -> /plans -> choose term -> seats ->
  quote -> confirm -> PAYMENT QR (HR scans to pay) -> after verified payment the
  backend activates the subscription and the bot sends receipt + expiry.

Uses python-telegram-bot if TELEGRAM_BOT_TOKEN is set, otherwise a DRY-RUN
console mode for testing. No card details/passwords are collected in chat.
Tokens stay in the backend env.
"""
import os
import json
import urllib.request

API_BASE = os.environ.get("API_BASE", "http://127.0.0.1:8000")
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
QR_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "payment_qr.jpg")
KIT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "workpulse_kit.zip")

PLANS = {
    "monthly": {"label": "Monthly", "unit_price": 125.0, "term_days": 31},
    "annual": {"label": "Annual", "unit_price": 1375.0, "term_days": 365},
}

HELP = (
    "WorkPulse plans:\n"
    "/plans - show monthly & annual plans\n"
    "/monthly - choose monthly\n"
    "/annual - choose annual\n"
    "/status - your subscription status\n"
    "/renew - renew\n"
    "/support - support link\n"
    "Tell me the plan and how many employees, and I'll calculate the price."
)


def quote(plan: str, seats: int) -> str:
    p = PLANS.get(plan, PLANS["monthly"])
    amount = round(p["unit_price"] * max(1, seats), 2)
    return (f"{p['label']} plan for {seats} employee(s): "
            f"₹{amount} for {p['term_days']} days.")


# per-chat state: plan + seats + stage + last order/payment
STATE: dict[int, dict] = {}


def _api_post(path: str, obj: dict) -> dict:
    req = urllib.request.Request(API_BASE + path,
                                 data=json.dumps(obj).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def respond(chat_id: int, text: str) -> tuple[str, bool, str]:
    """Return (reply_text, send_qr, action).

    action: '' | 'bill' (send bill+kit). Pure + testable without Telegram.
    """
    t = (text or "").strip().lower()
    st = STATE.setdefault(chat_id, {})
    stage = st.get("stage", "")

    # stage: waiting for the transaction id after the QR was shown
    if stage == "await_txn":
        txn = (text or "").strip()
        if txn.startswith("/"):
            st["stage"] = ""
        elif len(txn) >= 6:
            try:
                res = _api_post("/api/payments/verify-txn",
                                {"txn_id": txn, "plan": st.get("plan", "monthly"),
                                 "seats": st.get("seats", 1), "confirm": True})
            except Exception as e:
                return (f"Could not verify just now ({e}). Please try again by "
                        "sending the transaction id.", False, "")
            st["stage"] = "done"
            st["payment_id"] = res.get("payment_id")
            expiry = res.get("expiry", "")[:10]
            return ("✅ Payment verified! Your subscription is active.\n"
                    f"Plan: {res.get('plan')} · Seats: {res.get('seats')}\n"
                    f"Valid until: {expiry}\n"
                    f"Entitlement: {res.get('entitlement_id')}\n\n"
                    "Here is your bill and the WorkPulse kit 👇", False, "bill")
        else:
            return ("Please send the full transaction id / UTR number "
                    "(at least 6 characters).", False, "")

    if t in ("/start", "/help", "hi", "hello"):
        return ("Welcome to WorkPulse! 👋\n\n" + HELP +
                "\n\nExisting customer? Send your registered organization ID.", False, "")
    if t == "/plans":
        return ("Monthly: ₹125/employee/31 days\n"
                "Annual: ₹1375/employee/365 days\n\n"
                "Reply with /monthly or /annual, then the employee count.", False, "")
    if t.startswith("/monthly") or t.startswith("/annual"):
        st["plan"] = "annual" if t.startswith("/annual") else "monthly"
        st.pop("seats", None)
        st["stage"] = ""
        return f"{st['plan'].title()} selected. How many employees? (e.g. 10)", False, ""
    if t.isdigit():
        seats = max(1, int(t))
        plan = st.get("plan", "monthly")
        st["seats"] = seats
        return (quote(plan, seats) +
                "\n\nReply CONFIRM to get the payment QR and complete purchase.",
                False, "")
    if t == "confirm":
        plan = st.get("plan", "monthly")
        seats = st.get("seats", 0)
        if not seats:
            return "First tell me the plan and employee count (e.g. /monthly then 10).", False, ""
        st["stage"] = "await_txn"
        return ("Here is the payment QR. Scan it with your HR/bank app to pay "
                f"₹{round(PLANS[plan]['unit_price'] * seats, 2)}.\n\n"
                "After paying, send me the Transaction ID / UTR number so I can "
                "verify and activate your subscription.", True, "")
    if t == "/status":
        return "You have no active subscription yet. Use /plans to get started.", False, ""
    if t == "/renew":
        return "Use /plans to renew. Your data is preserved on renewal.", False, ""
    if t == "/support":
        return "Support: support@workpulse.com", False, ""
    return "I didn't understand. Try /plans or /help.", False, ""


def handle(text: str) -> str:                       # kept for dry-run / tests
    return respond(0, text)[0]


def run_stub():
    print("WorkPulse Telegram bot - DRY RUN (no TELEGRAM_BOT_TOKEN set).")
    print("Type a command (/plans, /monthly, 10, confirm, /status). Ctrl+C to exit.\n")
    while True:
        try:
            msg = input("you> ")
        except (EOFError, KeyboardInterrupt):
            print("\nbye")
            return
        reply, qr, action = respond(0, msg)
        print("bot>", reply, ("[+QR]" if qr else ""),
              ("[+BILL+KIT]" if action == "bill" else ""), "\n")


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
        reply, send_qr, action = respond(chat, update.message.text or "")
        if send_qr and os.path.isfile(QR_PATH):
            with open(QR_PATH, "rb") as photo:
                await update.message.reply_photo(photo, caption=reply)
        else:
            await update.message.reply_text(reply)

        if action == "bill":
            pid = STATE.get(chat, {}).get("payment_id")
            # send bill PDF
            if pid:
                bill = os.path.join(os.path.dirname(QR_PATH), f"bill_{pid}.pdf")
                if _download(f"{API_BASE}/api/payments/bill/{pid}", bill):
                    with open(bill, "rb") as f:
                        await update.message.reply_document(
                            f, filename=f"WorkPulse_Bill_{pid}.pdf",
                            caption="Your bill / receipt 🧾")
            # send the WorkPulse kit zip
            if os.path.isfile(KIT_PATH):
                with open(KIT_PATH, "rb") as z:
                    await update.message.reply_document(
                        z, filename="WorkPulse-Kit.zip",
                        caption="Your WorkPulse employee kit. Install steps inside.")
            await update.message.reply_text(
                "Thank you! Your subscription is active. Use /status anytime. "
                "Renew with /renew before expiry.")

    # longer timeouts for slow/remote connections (avoids bootstrap TimedOut)
    request = HTTPXRequest(connect_timeout=30, read_timeout=60, write_timeout=60,
                           pool_timeout=30)
    app = (Application.builder().token(BOT_TOKEN).request(request)
           .get_updates_request(request).build())
    for cmd in ("start", "help", "plans", "monthly", "annual", "status",
                "renew", "support"):
        app.add_handler(CommandHandler(cmd, on_text))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    print("Telegram bot running (polling)...")
    app.run_polling()


if __name__ == "__main__":
    if BOT_TOKEN:
        run_telegram()
    else:
        run_stub()