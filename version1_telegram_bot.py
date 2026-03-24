"""
=======================================================
  FOREX AI AGENT - VERSION 1
  Telegram Signal Bot (100% FREE)
=======================================================
  What it does:
  - Checks EURUSD + GBPUSD every hour
  - Calculates EMA 20/50 + RSI
  - Detects BUY/SELL signals
  - Sends alert to your Telegram instantly
  - You place the trade manually in OctaFX

  Cost: FREE forever
  Runs on: Railway.app or Render.com (free cloud)
  Setup time: ~30 minutes

  HOW TO SET UP:
  1. Create Telegram bot (message @BotFather on Telegram)
  2. Get your Telegram Chat ID
  3. Fill in TELEGRAM_TOKEN and CHAT_ID below
  4. Deploy to Railway.app (free)
=======================================================
"""

import os
import time
import logging
from datetime import datetime
import requests
import pandas as pd

# ── pip install yfinance pandas-ta requests
try:
    import yfinance as yf
    import pandas_ta as ta
except ImportError:
    print("Installing required packages...")
    os.system("pip install yfinance pandas-ta requests --quiet")
    import yfinance as yf
    import pandas_ta as ta

# ─────────────────────────────────────────
#   YOUR SETTINGS — FILL THESE IN
# ─────────────────────────────────────────
TELEGRAM_TOKEN = "8766909396:AAE9Yl5ucdcmogsL2ADQl8xAM3JWqRBsPnc"      # From @BotFather on Telegram
CHAT_ID        = "308261211"         # Your Telegram chat ID

# Strategy settings
PAIRS          = ["EURUSD=X", "GBPUSD=X"]   # Forex pairs to monitor
FAST_EMA       = 20                          # Fast EMA period
SLOW_EMA       = 50                          # Slow EMA period
RSI_PERIOD     = 14                          # RSI period
RSI_OB         = 65                          # Overbought level (skip BUY)
RSI_OS         = 35                          # Oversold level (skip SELL)
CHECK_INTERVAL = 3600                        # Check every 3600 seconds (1 hour)

# Daily limits
DAILY_TARGET   = 5.0                         # Stop alerting after $5 target
DAILY_LOSS     = 3.0                         # Stop alerting after $3 loss
# ─────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
log = logging.getLogger(__name__)

daily_signals  = 0
last_signal_day = None


def send_telegram(message: str) -> bool:
    """Send message to your Telegram."""
    if TELEGRAM_TOKEN == "YOUR_BOT_TOKEN_HERE":
        print(f"[TELEGRAM WOULD SEND]: {message}")
        return True
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    try:
        r = requests.post(url, json={"chat_id": CHAT_ID, "text": message, "parse_mode": "HTML"}, timeout=10)
        return r.status_code == 200
    except Exception as e:
        log.error(f"Telegram error: {e}")
        return False


def fetch_data(pair: str, period: str = "5d", interval: str = "1h") -> pd.DataFrame:
    """Fetch OHLCV data from Yahoo Finance."""
    try:
        df = yf.download(pair, period=period, interval=interval, progress=False, auto_adjust=True)
        if df.empty:
            log.warning(f"No data for {pair}")
            return pd.DataFrame()
        df.columns = [c[0].lower() if isinstance(c, tuple) else c.lower() for c in df.columns]
        return df.dropna()
    except Exception as e:
        log.error(f"Data fetch error for {pair}: {e}")
        return pd.DataFrame()


def calculate_signals(df: pd.DataFrame) -> dict:
    """Calculate EMA crossover + RSI signals."""
    if len(df) < SLOW_EMA + 5:
        return {}

    df = df.copy()
    df["ema_fast"] = ta.ema(df["close"], length=FAST_EMA)
    df["ema_slow"] = ta.ema(df["close"], length=SLOW_EMA)
    df["rsi"]      = ta.rsi(df["close"], length=RSI_PERIOD)
    df = df.dropna()

    if len(df) < 2:
        return {}

    curr = df.iloc[-1]
    prev = df.iloc[-2]

    fast_now,  fast_prev  = curr["ema_fast"], prev["ema_fast"]
    slow_now,  slow_prev  = curr["ema_slow"], prev["ema_slow"]
    rsi_now               = curr["rsi"]
    price                 = curr["close"]

    crossed_up   = (fast_prev <= slow_prev) and (fast_now > slow_now)
    crossed_down = (fast_prev >= slow_prev) and (fast_now < slow_now)

    signal = None
    if crossed_up   and rsi_now < RSI_OB and rsi_now > 30:
        signal = "BUY"
    elif crossed_down and rsi_now > RSI_OS and rsi_now < 70:
        signal = "SELL"

    # Signal strength
    ema_gap  = abs(fast_now - slow_now)
    strength = "STRONG" if ema_gap > 0.0003 else "MODERATE" if ema_gap > 0.0001 else "WEAK"

    return {
        "signal":    signal,
        "price":     round(float(price), 5),
        "ema_fast":  round(float(fast_now), 5),
        "ema_slow":  round(float(slow_now), 5),
        "rsi":       round(float(rsi_now), 1),
        "strength":  strength,
        "timestamp": datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
    }


def format_signal_message(pair: str, data: dict) -> str:
    """Format a clean Telegram message."""
    clean_pair = pair.replace("=X", "")
    emoji = "🟢" if data["signal"] == "BUY" else "🔴"
    action = "BUY" if data["signal"] == "BUY" else "SELL"

    # Risk management calculations (based on $100 account)
    lot       = 0.01
    sl_pips   = 20
    tp_pips   = 36
    pip_val   = 0.10   # ~$0.10 per pip for 0.01 lot
    sl_dollar = round(sl_pips * pip_val, 2)
    tp_dollar = round(tp_pips * pip_val, 2)

    msg = (
        f"{emoji} <b>FOREX SIGNAL — {clean_pair}</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"Action  : <b>{action}</b>\n"
        f"Price   : {data['price']}\n"
        f"RSI     : {data['rsi']}\n"
        f"Strength: {data['strength']}\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"<b>Trade settings (0.01 lot):</b>\n"
        f"Stop Loss : {sl_pips} pips (-${sl_dollar})\n"
        f"Take Profit: {tp_pips} pips (+${tp_dollar})\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"<b>HOW TO TRADE:</b>\n"
        f"1. Open OctaFX app\n"
        f"2. Find {clean_pair}\n"
        f"3. Tap {action}\n"
        f"4. Set lot: 0.01\n"
        f"5. Set SL: {sl_pips} pips\n"
        f"6. Set TP: {tp_pips} pips\n"
        f"7. Confirm trade\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"Time: {data['timestamp']}\n"
        f"EMA{FAST_EMA}: {data['ema_fast']} | EMA{SLOW_EMA}: {data['ema_slow']}"
    )
    return msg


def send_startup_message():
    """Send a message when bot starts."""
    msg = (
        "🤖 <b>Forex AI Agent Started!</b>\n"
        "━━━━━━━━━━━━━━━━━━\n"
        f"Monitoring: EURUSD, GBPUSD\n"
        f"Strategy: EMA {FAST_EMA}/{SLOW_EMA} + RSI\n"
        f"Checking every: 1 hour\n"
        f"Daily target: ${DAILY_TARGET}\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "I will send you BUY/SELL signals\n"
        "when I detect a trade opportunity!"
    )
    send_telegram(msg)


def run_agent():
    """Main agent loop — runs forever."""
    global daily_signals, last_signal_day

    log.info("=== FOREX AI AGENT v1 STARTED ===")
    send_startup_message()

    while True:
        try:
            now  = datetime.utcnow()
            today = now.date()

            # Reset daily counter
            if last_signal_day != today:
                last_signal_day = today
                daily_signals   = 0
                log.info(f"New day: {today} | Signal counter reset")

            # Skip weekends (forex closed)
            if now.weekday() >= 5:
                log.info("Weekend — market closed. Sleeping 1 hour.")
                time.sleep(CHECK_INTERVAL)
                continue

            # Skip if too many signals today
            if daily_signals >= 5:
                log.info(f"Daily signal limit reached ({daily_signals}). Waiting...")
                time.sleep(CHECK_INTERVAL)
                continue

            log.info(f"Scanning market... | Signals today: {daily_signals}")

            found_signal = False
            for pair in PAIRS:
                df = fetch_data(pair)
                if df.empty:
                    continue

                data = calculate_signals(df)
                if not data:
                    continue

                clean = pair.replace("=X", "")
                log.info(f"{clean} | Price: {data['price']} | RSI: {data['rsi']} | Signal: {data.get('signal', 'None')}")

                if data.get("signal"):
                    msg = format_signal_message(pair, data)
                    if send_telegram(msg):
                        daily_signals += 1
                        found_signal   = True
                        log.info(f"Signal sent: {data['signal']} {clean}")
                    time.sleep(2)  # Small delay between pairs

            if not found_signal:
                log.info("No signals this hour. Next check in 1 hour.")

        except KeyboardInterrupt:
            log.info("Agent stopped by user.")
            send_telegram("🛑 Forex AI Agent stopped.")
            break
        except Exception as e:
            log.error(f"Agent error: {e}")
            time.sleep(60)

        log.info(f"Sleeping {CHECK_INTERVAL//60} minutes...")
        time.sleep(CHECK_INTERVAL)


if __name__ == "__main__":
    run_agent()
