"""
Data Fetcher
============
Primary: MetaTrader5 Python library (ICMarkets MT5)
Fallback: CSV files for testing/backtesting
"""

import pandas as pd
import numpy as np
from datetime import datetime, timezone
from typing import Optional
import os

try:
    import MetaTrader5 as mt5
    MT5_AVAILABLE = True
except ImportError:
    MT5_AVAILABLE = False

# ─── CONFIG ───────────────────────────────────────────────────────────────────

MT5_LOGIN    = int(os.getenv("MT5_LOGIN", "0"))
MT5_PASSWORD = os.getenv("MT5_PASSWORD", "")
MT5_SERVER   = os.getenv("MT5_SERVER", "ICMarkets-Demo")

TIMEFRAME_MAP = {
    "M1":  mt5.TIMEFRAME_M1  if MT5_AVAILABLE else 1,
    "M5":  mt5.TIMEFRAME_M5  if MT5_AVAILABLE else 5,
    "M15": mt5.TIMEFRAME_M15 if MT5_AVAILABLE else 15,
    "H1":  mt5.TIMEFRAME_H1  if MT5_AVAILABLE else 60,
}

REQUIRED_COLS = ["open", "high", "low", "close", "tick_volume"]


# ─── MT5 FETCHER ──────────────────────────────────────────────────────────────

_mt5_initialized = False


MT5_PATH = r"C:\Program Files\MetaTrader 5\terminal64.exe"

def init_mt5() -> bool:
    global _mt5_initialized
    if not MT5_AVAILABLE:
        return False
    if _mt5_initialized:
        return True
    # Try with explicit terminal path first
    if mt5.initialize(path=MT5_PATH, login=MT5_LOGIN, password=MT5_PASSWORD, server=MT5_SERVER):
        _mt5_initialized = True
        print(f"[MT5] Connected to {MT5_SERVER}")
        return True
    # Fallback: init without params
    if mt5.initialize():
        _mt5_initialized = True
        print(f"[MT5] Connected (auto)")
        return True
    print(f"[MT5] Init failed: {mt5.last_error()}")
    return False


def fetch_mt5(symbol: str, timeframe: str = "M1", bars: int = 500) -> Optional[pd.DataFrame]:
    if not init_mt5():
        return None
    tf = TIMEFRAME_MAP.get(timeframe)
    if tf is None:
        print(f"[MT5] Unknown timeframe: {timeframe}")
        return None

    rates = mt5.copy_rates_from_pos(symbol, tf, 0, bars)
    if rates is None or len(rates) == 0:
        print(f"[MT5] No data for {symbol} {timeframe}: {mt5.last_error()}")
        global _mt5_initialized
        _mt5_initialized = False   # force reconnect next loop
        return None

    df = pd.DataFrame(rates)
    df["time"] = pd.to_datetime(df["time"], unit="s", utc=True)
    df = df.set_index("time")
    df = df.rename(columns={"real_volume": "volume"})

    # Normalize columns
    for col in ["open", "high", "low", "close", "tick_volume"]:
        if col not in df.columns:
            df[col] = 0.0

    # Spread: MT5 returns in points, convert to price
    symbol_info = mt5.symbol_info(symbol)
    point = symbol_info.point if symbol_info else 0.00001
    if "spread" in df.columns:
        df["spread_price"] = df["spread"] * point
    else:
        df["spread_price"] = 0.0

    return df[REQUIRED_COLS + ["spread_price"]]


def get_spread(symbol: str) -> tuple[float, float]:
    """Returns (current_spread_price, avg_spread_price)."""
    if not MT5_AVAILABLE or not _mt5_initialized:
        return 0.0, 1.0
    tick = mt5.symbol_info_tick(symbol)
    info = mt5.symbol_info(symbol)
    if tick is None or info is None:
        return 0.0, 1.0
    current_spread = (tick.ask - tick.bid)
    avg_spread = info.spread * info.point
    return float(current_spread), float(avg_spread)


# ─── CSV FALLBACK ─────────────────────────────────────────────────────────────

def fetch_csv(filepath: str) -> Optional[pd.DataFrame]:
    """
    Load CSV with columns: time, open, high, low, close, tick_volume
    time can be: unix epoch (int/float), or parseable datetime string.
    """
    try:
        df = pd.read_csv(filepath)
    except Exception as e:
        print(f"[CSV] Read error: {e}")
        return None

    df.columns = [c.strip().lower() for c in df.columns]

    # Parse time
    if "time" in df.columns:
        try:
            df["time"] = pd.to_datetime(df["time"], unit="s", utc=True)
        except Exception:
            df["time"] = pd.to_datetime(df["time"], utc=True)
        df = df.set_index("time")
    elif df.index.name == "time":
        pass
    else:
        df.index = pd.to_datetime(df.index, utc=True)

    for col in REQUIRED_COLS:
        if col not in df.columns:
            df[col] = 0.0

    if "spread_price" not in df.columns:
        df["spread_price"] = 0.0

    return df[REQUIRED_COLS + ["spread_price"]].sort_index()


# ─── UNIFIED FETCH ────────────────────────────────────────────────────────────

def fetch_data(
    symbol: str,
    timeframe: str = "M1",
    bars: int = 500,
    csv_path: Optional[str] = None,
) -> Optional[pd.DataFrame]:
    """
    Tries MT5 first, falls back to CSV if MT5 unavailable or returns None.
    """
    if MT5_AVAILABLE:
        df = fetch_mt5(symbol, timeframe, bars)
        if df is not None:
            return df

    if csv_path:
        print(f"[Fetch] Falling back to CSV: {csv_path}")
        return fetch_csv(csv_path)

    # Auto-discover CSV in data/ folder
    auto_path = os.path.join("data", f"{symbol}_{timeframe}.csv")
    if os.path.exists(auto_path):
        print(f"[Fetch] Auto-discovered CSV: {auto_path}")
        return fetch_csv(auto_path)

    print(f"[Fetch] No data source for {symbol} {timeframe}")
    return None


# ─── MULTI-PAIR CONVENIENCE ───────────────────────────────────────────────────

DEFAULT_PAIRS = [
    "GBPJPY", "EURUSD", "GBPUSD", "USDJPY",
    "AUDUSD", "USDCAD", "EURJPY", "XAUUSD",
]

def fetch_all(
    pairs: list = DEFAULT_PAIRS,
    timeframe: str = "M1",
    bars: int = 500,
) -> dict[str, pd.DataFrame]:
    """Returns dict of {symbol: DataFrame} for all pairs that succeed."""
    results = {}
    for pair in pairs:
        df = fetch_data(pair, timeframe, bars)
        if df is not None:
            results[pair] = df
    print(f"[Fetch] Loaded {len(results)}/{len(pairs)} pairs")
    return results
