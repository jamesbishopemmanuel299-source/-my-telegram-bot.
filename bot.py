import os
import logging
import asyncio
from statistics import mean
import httpx
import websockets
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("bonago-bot")

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
DERIV_APP_ID = os.getenv("DERIV_APP_ID", "1089").strip()
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
DEFAULT_SYMBOL = os.getenv("DEFAULT_SYMBOL", "1HZ100V")
ALLOWED_SYMBOLS = {"1HZ10V", "1HZ25V", "1HZ50V", "1HZ75V", "1HZ100V", "R_10", "R_25", "R_50", "R_75", "R_100"}

def ema(values, period):
    if len(values) < period:
        return None
    alpha = 2 / (period + 1)
    result = mean(values[:period])
    for value in values[period:]:
        result = value * alpha + result * (1 - alpha)
    return result

def rsi(values, period=14):
    if len(values) <= period:
        return None
    changes = [values[i] - values[i-1] for i in range(1, len(values))]
    gains = [max(x, 0) for x in changes[-period:]]
    losses = [max(-x, 0) for x in changes[-period:]]
    avg_gain, avg_loss = mean(gains), mean(losses)
    if avg_loss == 0:
        return 100.0
    return 100 - (100 / (1 + avg_gain / avg_loss))

async def get_ticks(symbol):
    uri = f"wss://ws.derivws.com/websockets/v3?app_id={DERIV_APP_ID}"
    async with websockets.connect(uri, open_timeout=15, close_timeout=5) as ws:
        await ws.send(__import__("json").dumps({
            "ticks_history": symbol, "count": 120, "end": "latest", "style": "ticks"
        }))
        response = __import__("json").loads(await asyncio.wait_for(ws.recv(), timeout=20))
        if response.get("error"):
            raise ValueError(response["error"].get("message", "Deriv market data error"))
        prices = [float(x) for x in response.get("history", {}).get(" prices", [])]
        if not prices:
            prices = [float(x) for x in response.get("history", {}).get("prices", [])]
        if len(prices) < 30:
            raise ValueError("Not enough recent ticks were returned.")
        return prices

async def groq_commentary(symbol, price, fast, slow, strength, rsi_value, direction):
    if not GROQ_API_KEY:
        return "AI commentary is not configured. Add GROQ_API_KEY in your hosting environment to enable it."
    prompt = (
        f"Give concise educational market commentary for Deriv symbol {symbol}. "
        f"Latest tick {price}; EMA9 {fast:.5f}; EMA21 {slow:.5f}; RSI14 {rsi_value:.1f}; "
        f"rule-based bias {direction}; EMA spread {strength:.5f}. Explain uncertainty, "
        "avoid certainty or guaranteed-profit language, and do not tell the user to risk money."
    )
    async with httpx.AsyncClient(timeout=25) as client:
        response = await client.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
            json={"model": GROQ_MODEL, "messages": [{"role": "user", "content": prompt}], "temperature": 0.2}
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 BONAGO AI Trading Assistant\n\n"
        "I read Deriv market ticks and provide educational signals. This version does NOT place trades.\n\n"
        "/signal [symbol] — analyse a market\n"
        "/markets — supported symbols\n"
        "/status — bot configuration\n"
        "/help — commands\n\n"
        "Example: /signal 1HZ100V"
    )

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await start(update, context)

async def markets(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Supported Deriv symbols:\n" + "\n".join(sorted(ALLOWED_SYMBOLS)))

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🟢 Bot online\n"
        f"Default market: {DEFAULT_SYMBOL}\n"
        f"Deriv market data: configured (App ID {DERIV_APP_ID})\n"
        f"Groq AI: {'enabled' if GROQ_API_KEY else 'not configured'}\n"
        "Trading execution: DISABLED — analysis/signals only."
    )

async def signal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    symbol = context.args[0].upper() if context.args else DEFAULT_SYMBOL
    if symbol not in ALLOWED_SYMBOLS:
        await update.message.reply_text("Unsupported symbol. Use /markets to see available symbols.")
        return
    msg = await update.message.reply_text(f"⏳ Fetching live {symbol} ticks and calculating indicators…")
    try:
        prices = await get_ticks(symbol)
        fast, slow = ema(prices, 9), ema(prices, 21)
        current_rsi = rsi(prices)
        direction = "BULLISH" if fast > slow else "BEARISH" if fast < slow else "NEUTRAL"
        if current_rsi >= 70:
            momentum = "overbought zone"
        elif current_rsi <= 30:
            momentum = "oversold zone"
        else:
            momentum = "middle range"
        commentary = await groq_commentary(symbol, prices[-1], fast, slow, abs(fast-slow), current_rsi, direction)
        await msg.edit_text(
            f"📊 {symbol} MARKET ANALYSIS\n\n"
            f"Latest tick: {prices[-1]}\nEMA 9: {fast:.5f}\nEMA 21: {slow:.5f}\n"
            f"RSI 14: {current_rsi:.1f} ({momentum})\n\n"
            f"Rule-based bias: {direction}\n\n🤖 AI commentary:\n{commentary}\n\n"
            "⚠️ Educational signal only, not a trade instruction. Tick indicators can change quickly. "
            "No trade has been placed."
        )
    except Exception as exc:
        log.exception("Signal request failed")
        await msg.edit_text(f"Could not analyse {symbol}: {str(exc)[:250]}")

def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN is missing. Set it in the hosting environment.")
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("markets", markets))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("signal", signal))
    log.info("BONAGO Telegram bot starting")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
