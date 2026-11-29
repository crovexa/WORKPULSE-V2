@echo off
REM ===== WorkPulse HOLDER bot (for the owner - see who paid + bills) =====
REM Fill in your values, then double-click this file.
REM BOT_SERVICE_TOKEN must be the SAME value set on Render (bot_service_token).

set API_BASE=https://workpulse-api-4ac4.onrender.com
set BOT_SERVICE_TOKEN=change-me-bot-token
set TELEGRAM_HOLDER_BOT_TOKEN=PASTE_YOUR_HOLDER_BOT_TOKEN_HERE

cd /d "%~dp0"
python holder_bot.py
pause