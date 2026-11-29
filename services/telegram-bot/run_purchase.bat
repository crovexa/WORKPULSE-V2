@echo off
REM ===== WorkPulse PURCHASE bot (for HR / new customers) =====
REM Fill in your values, then double-click this file.

set API_BASE=https://workpulse-api-4ac4.onrender.com
set BOT_SERVICE_TOKEN=change-me-bot-token
set TELEGRAM_BOT_TOKEN=PASTE_YOUR_PURCHASE_BOT_TOKEN_HERE

cd /d "%~dp0"
python bot.py
pause