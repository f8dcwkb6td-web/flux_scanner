"""
Main Loop — Signal Intelligence Runner
========================================
Runs every 60s on PythonAnywhere (free tier) or any always-on host.
Fetches data for all pairs → detects signals → stores → alerts.

Setup:
    pip install MetaTrader5 gspread google-auth requests pandas numpy

Environment variables (set in PythonAnywhere or .env):
    MT5_LOGIN, MT5_PASSWORD, MT5_SERVER
    GOOGLE_CREDENTIALS_JSON   (or GOOGLE_CREDENTIALS_PATH)
    GSHEET_NAME
    DISCORD_WEBHOOK_URL
    TELEGRAM_BOT_TOKEN
    TELEGRAM_CHANNEL_ID
    DISCORD_PING_ROLE_ID      (optional, for @role pings on EXTREME)
"""

import time
import traceback
from datetime import datetime, timezone

from data_fetcher import fetch_data, get_spread, DEFAULT_PAIRS
from engine import build_signal
from storage import store_signal
from alerts import send_alert

# ─── CONFIG ───────────────────────────────────────────────────────────────────

PAIRS     = ["GBPJPY", "EURJPY"]   # Best performers — 59%+ WR, +0.18R+ expectancy        # override with your pair list
TIMEFRAME = "M1"
BARS      = 300
INTERVAL  = 60                   # seconds between loops

# Dedup: don't re-alert same signal within this many seconds
DEDUP_WINDOW = 300               # 5 minutes
_last_signal: dict[str, float] = {}   # {symbol: last_epoch}


# ─── LOOP ─────────────────────────────────────────────────────────────────────

def should_send(symbol: str) -> bool:
    now = time.time()
    last = _last_signal.get(symbol, 0)
    if now - last < DEDUP_WINDOW:
        return False
    _last_signal[symbol] = now
    return True


def run_once():
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    print(f"\n{'='*50}")
    print(f"[Loop] Scan at {now_utc}")
    print(f"{'='*50}")

    signals_sent = 0

    for symbol in PAIRS:
        try:
            df = fetch_data(symbol, TIMEFRAME, BARS)
            if df is None or len(df) < 50:
                continue

            spread, avg_spread = get_spread(symbol)
            signal = build_signal(df, symbol, spread=spread, avg_spread=avg_spread)

            if signal is None:
                continue

            print(f"[Signal] {symbol}: {signal.signal} {signal.confidence:.1f}% ({signal.tag})")

            if not should_send(symbol):
                print(f"[Dedup] Skipping {symbol}, sent recently.")
                continue

            store_signal(signal)
            send_alert(signal)
            signals_sent += 1

        except Exception:
            print(f"[Error] {symbol}:")
            traceback.print_exc()

    print(f"[Loop] Done — {signals_sent} signal(s) sent.")


def main():
    print("╔══════════════════════════════════════╗")
    print("║   Signal Intelligence Engine v1.0    ║")
    print("╚══════════════════════════════════════╝")

    while True:
        try:
            run_once()
        except KeyboardInterrupt:
            print("\n[Runner] Stopped by user.")
            break
        except Exception:
            print("[Runner] Unhandled exception in loop:")
            traceback.print_exc()

        print(f"[Sleep] Next scan in {INTERVAL}s...")
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
