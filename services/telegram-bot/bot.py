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

API_BASE = os.environ.get("API_BASE", "http://127.0.0.1:8000")
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
QR_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "payment_qr.jpg")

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


# per-chat state: plan + seats
STATE: dict[int, dict] = {}


def respond(chat_id: int, text: str) -> tuple[str, bool]:
    """Return (reply_text, send_qr). Pure + testable without Telegram."""
    t = (text or "").strip().lower()
    st = STATE.setdefault(chat_id, {})

    if t in ("/start", "/help", "hi", "hello"):
        return ("Welcome to WorkPulse! 👋\n\n" + HELP +
                "\n\nExisting customer? Send your registered organization ID.", False)
    if t == "/plans":
        return ("Monthly: ₹125/employee/31 days\n"
                "Annual: ₹1375/employee/365 days\n\n"
                "Reply with /monthly or /annual, then the employee count.", False)
    if t.startswith("/monthly") or t.startswith("/annual"):
        st["plan"] = "annual" if t.startswith("/annual") else "monthly"
        st.pop("seats", None)
        return f"{st['plan'].title()} selected. How many employees? (e.g. 10)", False
    if t.isdigit():
        seats = max(1, int(t))
        plan = st.get("plan", "monthly")
        st["seats"] = seats
        return (quote(plan, seats) +
                "\n\nReply CONFIRM to get the payment QR and complete purchase.",
                False)
    if t == "confirm":
        plan = st.get("plan", "monthly")
        seats = st.get("seats", 0)
        if not seats:
            return "First tell me the plan and employee count (e.g. /monthly then 10).", False
        return ("Here is the payment QR. Scan it with your HR/bank app to pay "
                f"₹{round(PLANS[plan]['unit_price'] * seats, 2)}.\n\n"
                "After payment, your subscription activates automatically and "
                "you'll receive a receipt here.", True)
    if t == "/status":
        return "You have no active subscription yet. Use /plans to get started.", False
    if t == "/renew":
        return "Use /plans to renew. Your data is preserved on renewal.", False
    if t == "/support":
        return "Support: support@workpulse.com", False
    return "I didn't understand. Try /plans or /help.", False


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
        reply, qr = respond(0, msg)
        print("bot>", reply, ("[+QR]" if qr else ""), "\n")


def run_telegram():
    from telegram import Update
    from telegram.ext import (Application, CommandHandler, MessageHandler,
                              ContextTypes, filters)
    from telegram.request import HTTPXRequest

    async def on_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        reply, send_qr = respond(update.effective_chat.id, update.message.text or "")
        if send_qr and os.path.isfile(QR_PATH):
            with open(QR_PATH, "rb") as photo:
                await update.message.reply_photo(photo, caption=reply)
        else:
            await update.message.reply_text(reply)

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