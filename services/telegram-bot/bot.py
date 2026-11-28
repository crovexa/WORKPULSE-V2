"""WorkPulse Telegram purchase bot (V2).

Implements the purchase conversation flow:
  /start -> greeting (new vs existing) -> /plans -> choose term -> seats ->
  quote -> confirm -> checkout -> (webhook activates) -> receipt + expiry.

This is a SAFE STUB: it uses python-telegram-bot if TELEGRAM_BOT_TOKEN is set,
otherwise it runs in DRY-RUN mode and prints the conversation to the console so
the flow can be tested without a real bot token. The owner plugs in the real
token + payment provider later; no secrets are ever sent to the client.

Never collect card details / passwords in chat. Keep tokens in backend env.
"""
import os
import sys

API_BASE = os.environ.get("API_BASE", "http://127.0.0.1:8000")
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")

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


def handle(text: str) -> str:
    """Pure conversation handler (testable without Telegram)."""
    t = text.strip().lower()
    if t in ("/start", "/help", "hi", "hello"):
        return ("Welcome to WorkPulse! 👋\n\n" + HELP +
                "\n\nExisting customer? Send your registered organization ID.")
    if t == "/plans":
        return ("Monthly: ₹125/employee/31 days\n"
                "Annual: ₹1375/employee/365 days\n\n"
                "Reply with /monthly or /annual, then the employee count.")
    if t.startswith("/monthly") or t.startswith("/annual"):
        plan = "annual" if t.startswith("/annual") else "monthly"
        return f"{plan.title()} selected. How many employees? (e.g. 10)"
    if t.isdigit():
        # In a real bot the last selected plan would be stored per chat.
        return quote("monthly", int(t)) + "\n\nReply CONFIRM to proceed to payment."
    if t == "confirm":
        return ("Opening secure checkout… (stub). After verified payment your "
                "subscription activates automatically and you'll get a receipt.")
    if t == "/status":
        return "You have no active subscription yet. Use /plans to get started."
    if t == "/renew":
        return "Use /plans to renew. Your data is preserved on renewal."
    if t == "/support":
        return "Support: support@workpulse.com"
    return "I didn't understand. Try /plans or /help."


def run_stub():
    print("WorkPulse Telegram bot - DRY RUN (no TELEGRAM_BOT_TOKEN set).")
    print("Type a command (/plans, /monthly, 10, confirm, /status). Ctrl+C to exit.\n")
    while True:
        try:
            msg = input("you> ")
        except (EOFError, KeyboardInterrupt):
            print("\nbye")
            return
        print("bot>", handle(msg), "\n")


def run_telegram():
    from telegram import Update
    from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

    async def on_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text(handle(update.message.text or ""))

    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", on_text))
    app.add_handler(CommandHandler("help", on_text))
    app.add_handler(CommandHandler("plans", on_text))
    app.add_handler(CommandHandler("monthly", on_text))
    app.add_handler(CommandHandler("annual", on_text))
    app.add_handler(CommandHandler("status", on_text))
    app.add_handler(CommandHandler("renew", on_text))
    app.add_handler(CommandHandler("support", on_text))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    print("Telegram bot running (polling)...")
    app.run_polling()


if __name__ == "__main__":
    if BOT_TOKEN:
        run_telegram()
    else:
        run_stub()