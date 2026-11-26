# BONAGO AI Telegram Trading Assistant

A Telegram bot that reads public Deriv tick history, calculates EMA 9 / EMA 21 / RSI 14, and optionally asks Groq for a short explanation.

## Important safety boundary

This repository is an **analysis and signal assistant only**. It does not connect to a trading account, request account tokens, or place trades. Signals are not guarantees and should not be treated as financial advice. Test any strategy independently before risking funds.

## Create the Telegram bot

1. Message [@BotFather](https://t.me/BotFather) on Telegram.
2. Send `/newbot` and follow the prompts.
3. Copy the bot token. Keep it secret.

## Deploy on Render

1. Create a Render account and connect this GitHub repository.
2. Choose **New → Blueprint** and select the repository, or create a Background Worker manually.
3. Add environment variable `BOT_TOKEN` with the token from BotFather.
4. Optionally add `GROQ_API_KEY` to enable AI commentary.
5. Deploy. The worker must remain running for the bot to respond.

## Environment variables

- `BOT_TOKEN` — required Telegram token (never commit it).
- `GROQ_API_KEY` — optional Groq API key for AI commentary.
- `GROQ_MODEL` — optional model name; default `llama-3.3-70b-versatile`.
- `DERIV_APP_ID` — Deriv WebSocket app ID; default `1089`.
- `DEFAULT_SYMBOL` — default market; default `1HZ100V`.

## Telegram commands

- `/start` — welcome and instructions
- `/signal [symbol]` — fetch recent ticks and calculate indicators
- `/markets` — list supported symbols
- `/status` — show configuration
- `/help` — show help

Example: `/signal 1HZ100V`

## Run locally

```bash
python -m pip install -r requirements.txt
export BOT_TOKEN="your-token"
python bot.py
```

Never place secrets in source code, GitHub commits, screenshots, or Telegram messages.
