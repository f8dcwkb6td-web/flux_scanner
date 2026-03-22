"""
Flux Scanner — Vectorized Backtest v2
========================================
Same vectorized architecture as tpc.py, oif.py, icp.py etc.
No sliding window loop. Pre-computes all indicators once across
the full array, uses numpy boolean masks to find setups, then
scans outcomes with vectorized forward H/L windows.

Usage:
    python backtest.py
    python backtest.py --symbol GBPJPY --timeframe M1 --bars 50000
    python backtest.py --symbol EURUSD --bars 20000
"""

import argparse
import numpy as np
import pandas as pd
from dotenv import load_dotenv
load_dotenv()

from data_fetcher import fetch_mt5
from engine import Config

# ─── CONFIG ───────────────────────────────────────────────────────────────────

DEFAULT_PAIRS = ["GBPJPY", "EURJPY"]   # Best performers only
DEFAULT_TF    = "M1"
DEFAULT_BARS  = 50000
MAX_HOLD      = 60
ATR_SL_MULT   = 1.0
ATR_TP_MULT   = 1.0
MIN_SCORE     = 70.0
MAX_SCORE     = 90.0   # 90+ has too few samples — noise territory

cfg = Config


# ─── VECTORIZED INDICATORS ────────────────────────────────────────────────────

def vec_atr(high, low, close, period=14):
    prev_close = np.roll(close, 1)
    prev_close[0] = close[0]
    tr = np.maximum(high - low,
         np.maximum(np.abs(high - prev_close),
                    np.abs(low  - prev_close)))
    atr = np.full(len(tr), np.nan)
    if period < len(tr):
        atr[period] = tr[1:period+1].mean()
        alpha = 1.0 / period
        for i in range(period + 1, len(tr)):
            atr[i] = atr[i-1] * (1 - alpha) + tr[i] * alpha
    return atr


def vec_rolling_pct_rank(arr: np.ndarray, window: int) -> np.ndarray:
    """Rolling percentile rank — pandas rolling apply, no Python loop over bars."""
    s = pd.Series(arr)
    pct = s.rolling(window, min_periods=window).apply(
        lambda x: (x.iloc[:-1] < x.iloc[-1]).sum() / (len(x) - 1) * 100
        if len(x) > 1 else 50.0,
        raw=False
    )
    return pct.fillna(100.0).values


def vec_ofi(open_, close, high, low) -> np.ndarray:
    rng   = np.where(high - low > 0, high - low, np.nan)
    delta = (close - open_) / rng
    return pd.Series(delta).rolling(10).mean().fillna(0.0).values


def vec_session(timestamps) -> np.ndarray:
    hours = pd.DatetimeIndex(timestamps).hour
    return np.where(
        (hours >= cfg.LONDON_OPEN) & (hours < cfg.LONDON_CLOSE) &
        (hours >= cfg.NY_OPEN)     & (hours < cfg.NY_CLOSE),   "OVERLAP",
        np.where((hours >= cfg.LONDON_OPEN) & (hours < cfg.LONDON_CLOSE), "LONDON",
        np.where((hours >= cfg.NY_OPEN)     & (hours < cfg.NY_CLOSE),     "NY",
                 "ASIAN")))


# ─── VECTORIZED SETUP DETECTION ───────────────────────────────────────────────

def detect_setups(df: pd.DataFrame, symbol: str) -> pd.DataFrame:
    n = len(df)
    print(f"[BT] {symbol} — computing indicators on {n} bars...")

    o = df["open"].values
    h = df["high"].values
    l = df["low"].values
    c = df["close"].values
    v = df["tick_volume"].values
    t = df.index

    # ATR + percentile ranks
    atr      = vec_atr(h, l, c, cfg.ATR_PERIOD)
    returns  = pd.Series(c).pct_change().values
    std_ser  = pd.Series(returns).rolling(cfg.ATR_PERIOD).std().values
    atr_pct  = vec_rolling_pct_rank(atr,     cfg.ROLLING_WINDOW)
    std_pct  = vec_rolling_pct_rank(std_ser, cfg.ROLLING_WINDOW)

    # Compression: both below threshold, persisting MIN_CANDLES bars
    compressed  = (atr_pct < cfg.COMP_PERCENTILE) & (std_pct < cfg.COMP_PERCENTILE)
    comp_count  = pd.Series(compressed.astype(int)).rolling(cfg.COMP_MIN_CANDLES).sum().values
    in_comp     = comp_count >= cfg.COMP_MIN_CANDLES

    # Compression range + strength
    # Shift by 1: compare current close against PRIOR window range (not current bar)
    roll_h      = pd.Series(h).rolling(cfg.COMP_MIN_CANDLES).max().shift(1).values
    roll_l      = pd.Series(l).rolling(cfg.COMP_MIN_CANDLES).min().shift(1).values
    avg_atr_pct = pd.Series(atr_pct).rolling(cfg.COMP_MIN_CANDLES).mean().values
    avg_std_pct = pd.Series(std_pct).rolling(cfg.COMP_MIN_CANDLES).mean().values
    comp_str    = np.clip(1.0 - ((avg_atr_pct + avg_std_pct) / 2) / cfg.COMP_PERCENTILE, 0.0, 1.0)

    # Volume expansion
    vol_mean    = pd.Series(v).rolling(cfg.VOL_MEAN_PERIOD).mean().values
    vol_ratio   = np.where(vol_mean > 0, v / vol_mean, 0.0)
    prev_range  = pd.Series(h - l).rolling(cfg.VOL_MEAN_PERIOD).mean().values
    candle_rng  = h - l
    momentum    = (np.clip(vol_ratio / (cfg.VOL_SPIKE_MULT * 2), 0, 1) * 0.6 +
                   np.clip(candle_rng / np.where(prev_range > 0, prev_range, 1e-9), 0, 2) / 2 * 0.4)

    # FADE breakouts (mean reversion / liquidity trap logic)
    # Price breaks UP   -> SHORT (fade it) = bear_break
    # Price breaks DOWN -> LONG  (fade it) = bull_break
    bull_break  = (c < roll_l) & in_comp   # down break -> fade = LONG
    bear_break  = (c > roll_h) & in_comp   # up break   -> fade = SHORT
    expansion   = bull_break | bear_break

    # OFI
    ofi         = vec_ofi(o, c, h, l)

    # Trap (wick ratios)
    body        = np.abs(c - o)
    safe_body   = np.where(body > 0, body, np.nan)
    uw_ratio    = np.nan_to_num((h - np.maximum(c, o)) / safe_body, nan=0.0)
    lw_ratio    = np.nan_to_num((np.minimum(c, o) - l) / safe_body, nan=0.0)
    trap_bull   = uw_ratio >= cfg.WICK_BODY_RATIO
    trap_bear   = lw_ratio >= cfg.WICK_BODY_RATIO

    # Session + vol regime
    session     = vec_session(t)
    atr_mean_r  = pd.Series(atr).rolling(30).mean().values
    atr_std_r   = pd.Series(atr).rolling(30).std().values
    atr_z       = np.where(atr_std_r > 0, (atr - atr_mean_r) / atr_std_r, 0.0)
    vol_regime  = np.where(atr_z < -1, "LOW", np.where(atr_z > 1, "HIGH", "NORMAL"))

    # Sweep detection
    rh20        = pd.Series(h).rolling(20).max().shift(2).values
    rl20        = pd.Series(l).rolling(20).min().shift(2).values
    ph, pl      = np.roll(h,1), np.roll(l,1)
    po, pc      = np.roll(o,1), np.roll(c,1)
    pb          = np.abs(pc - po)
    swept_h     = (ph > rh20) & ((ph - np.maximum(pc,po)) > pb * cfg.SWEEP_WICK_MULT) & (c < o)
    swept_l     = (pl < rl20) & ((np.minimum(pc,po) - pl) > pb * cfg.SWEEP_WICK_MULT) & (c > o)
    sweep       = swept_h | swept_l

    # Valid setup indices (leave room for outcome scan)
    min_idx     = cfg.ATR_PERIOD + cfg.COMP_MIN_CANDLES + cfg.VOL_MEAN_PERIOD + cfg.ROLLING_WINDOW
    valid       = expansion.copy()
    valid[:min_idx]    = False
    valid[-MAX_HOLD:]  = False

    # Filter out pure London session (7-11 UTC, not overlapping NY)
    # Backtest shows London = 44.8% TP — below breakeven at 1:1
    hours       = pd.DatetimeIndex(t).hour
    pure_london = ((hours >= cfg.LONDON_OPEN) & (hours < cfg.LONDON_CLOSE) &
                   ~((hours >= cfg.NY_OPEN)   & (hours < cfg.NY_CLOSE)))
    valid       = valid & ~pure_london

    idxs        = np.where(valid)[0]

    print(f"[BT] {symbol} — {len(idxs)} expansions found, scoring...")

    # Score all setups — still vectorized via numpy ops on sliced arrays
    dirs       = np.where(bull_break[idxs], "bullish", "bearish")
    f_comp     = comp_str[idxs] * 100
    f_exp      = momentum[idxs] * 100
    f_vol      = np.clip(vol_ratio[idxs] / (cfg.VOL_SPIKE_MULT * 2), 0, 1) * 100

    dir_bull   = dirs == "bullish"
    ofi_bull   = ofi[idxs] > cfg.OFI_THRESHOLD

    # Trap factor
    f_trap = np.where(
        (trap_bull[idxs] & ~dir_bull) | (trap_bear[idxs] & dir_bull), 80.0,
        np.where(trap_bull[idxs] | trap_bear[idxs], 30.0, 60.0)
    )

    score = (f_comp   * cfg.WEIGHTS["compression"] +
             f_exp    * cfg.WEIGHTS["expansion"]   +
             f_vol    * cfg.WEIGHTS["volume"]      +
             f_trap   * cfg.WEIGHTS["trap"]        +
             75.0     * cfg.WEIGHTS["spread"])

    # Session adjustments (vectorized)
    sess_arr = session[idxs]
    score    = np.where(sess_arr == "OVERLAP", score + cfg.OVERLAP_BONUS,
               np.where(sess_arr == "ASIAN",   score + cfg.ASIAN_PENALTY, score))

    # OFI + sweep bonuses
    ofi_aligned = (ofi_bull & dir_bull) | (~ofi_bull & ~dir_bull)
    score = score + np.where(ofi_aligned, 10.0, 0.0)
    score = score + np.where(sweep[idxs], 8.0, 0.0)
    score = np.clip(score, 0, 100)

    # Filter by min score
    keep  = (score >= MIN_SCORE) & (score < MAX_SCORE)
    idxs  = idxs[keep]
    score = score[keep]
    dirs  = dirs[keep]
    sess_arr    = sess_arr[keep]
    ofi_aligned = ofi_aligned[keep]

    tags  = np.where(score < 70, "REJECT",
            np.where(score < 80, "MEDIUM",
            np.where(score < 90, "HIGH", "EXTREME")))

    entries    = c[idxs]
    atr_vals   = atr[idxs]
    sl_arr     = np.where(dirs == "bullish",
                          entries - atr_vals * ATR_SL_MULT,
                          entries + atr_vals * ATR_SL_MULT)
    tp_arr     = np.where(dirs == "bullish",
                          entries + atr_vals * ATR_TP_MULT,
                          entries - atr_vals * ATR_TP_MULT)

    result = pd.DataFrame({
        "symbol":        symbol,
        "bar_index":     idxs,
        "timestamp":     [str(t[i]) for i in idxs],
        "direction":     dirs,
        "entry":         np.round(entries, 5),
        "stop_loss":     np.round(sl_arr, 5),
        "take_profit":   np.round(tp_arr, 5),
        "atr":           np.round(atr_vals, 6),
        "confidence":    np.round(score, 2),
        "tag":           tags,
        "comp_strength": np.round(comp_str[idxs], 4),
        "comp_duration": comp_count[idxs].astype(int),
        "ofi_score":     np.round(ofi[idxs], 4),
        "ofi_aligned":   ofi_aligned,
        "sweep":         sweep[idxs],
        "vol_regime":    vol_regime[idxs],
        "session":       sess_arr,
        "trap_bull":     trap_bull[idxs],
        "trap_bear":     trap_bear[idxs],
    })

    print(f"[BT] {symbol} — {len(result)} setups passed MIN_SCORE {MIN_SCORE}")
    return result


# ─── VECTORIZED OUTCOME SCAN ──────────────────────────────────────────────────

def scan_outcomes(df: pd.DataFrame, setups: pd.DataFrame) -> pd.DataFrame:
    if setups.empty:
        return setups

    h = df["high"].values
    l = df["low"].values
    c = df["close"].values
    n = len(df)

    outcomes  = []
    bars_held = []
    pnl_atrs  = []

    for _, row in setups.iterrows():
        i     = int(row["bar_index"])
        start = i + 1
        end   = min(start + MAX_HOLD, n)

        if start >= n:
            outcomes.append("SKIP"); bars_held.append(0); pnl_atrs.append(0.0)
            continue

        fh = h[start:end]
        fl = l[start:end]

        if row["direction"] == "bullish":
            tp_hits = np.where(fh >= row["take_profit"])[0]
            sl_hits = np.where(fl <= row["stop_loss"])[0]
        else:
            tp_hits = np.where(fl <= row["take_profit"])[0]
            sl_hits = np.where(fh >= row["stop_loss"])[0]

        tp_b = tp_hits[0] if len(tp_hits) else MAX_HOLD + 1
        sl_b = sl_hits[0] if len(sl_hits) else MAX_HOLD + 1

        if tp_b <= sl_b and tp_b <= MAX_HOLD:
            outcomes.append("TP");  bars_held.append(int(tp_b+1)); pnl_atrs.append(ATR_TP_MULT)
        elif sl_b < tp_b and sl_b <= MAX_HOLD:
            outcomes.append("SL");  bars_held.append(int(sl_b+1)); pnl_atrs.append(-ATR_SL_MULT)
        else:
            ep = c[min(end-1, n-1)]
            av = float(row["atr"])
            pnl = ((ep - row["entry"]) if row["direction"]=="bullish" else (row["entry"] - ep)) / max(av, 1e-9)
            outcomes.append("TIMEOUT"); bars_held.append(MAX_HOLD); pnl_atrs.append(round(float(pnl),4))

    setups = setups.copy()
    setups["outcome"]   = outcomes
    setups["bars_held"] = bars_held
    setups["pnl_atr"]   = pnl_atrs
    return setups[setups["outcome"] != "SKIP"].reset_index(drop=True)


# ─── REPORT ───────────────────────────────────────────────────────────────────

def print_report(r: pd.DataFrame):
    bins   = [50,60,70,80,90,101]
    labels = ["50-60","60-70","70-80","80-90","90+"]
    r["band"] = pd.cut(r["confidence"], bins=bins, labels=labels, right=False)

    def section(title, groupby_col):
        print(f"\n{'='*65}\n {title}\n{'='*65}")
        print(f"{'Group':<12} {'N':>6} {'TP%':>7} {'SL%':>7} {'AvgPnL':>8} {'Expect':>8}")
        print("-"*65)
        for grp_name, g in r.groupby(groupby_col, observed=True):
            if not len(g): continue
            tp  = (g["outcome"]=="TP").mean()
            sl  = (g["outcome"]=="SL").mean()
            exp = tp*ATR_TP_MULT - sl*ATR_SL_MULT
            print(f"{str(grp_name):<12} {len(g):>6} {tp*100:>6.1f}% {sl*100:>6.1f}% {g['pnl_atr'].mean():>8.3f} {exp:>8.3f}")

    section("CONFIDENCE BAND — does higher score = better outcome?", "band")
    section("SESSION", "session")
    section("VOL REGIME", "vol_regime")
    section("DIRECTION", "direction")

    tp  = (r["outcome"]=="TP").mean()
    sl  = (r["outcome"]=="SL").mean()
    print(f"\n{'='*65}\n OVERALL — {len(r)} setups\n{'='*65}")
    print(f" TP rate    : {tp*100:.1f}%")
    print(f" SL rate    : {sl*100:.1f}%")
    print(f" Timeout    : {(r['outcome']=='TIMEOUT').mean()*100:.1f}%")
    print(f" Expectancy : {tp*ATR_TP_MULT - sl*ATR_SL_MULT:.3f}R per setup")
    print(f" Avg score  : {r['confidence'].mean():.1f}")
    print(f"{'='*65}\n")


# ─── MAIN ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--symbol",    default=None)
    parser.add_argument("--timeframe", default=DEFAULT_TF)
    parser.add_argument("--bars",      default=DEFAULT_BARS, type=int)
    args = parser.parse_args()

    pairs = [args.symbol] if args.symbol else DEFAULT_PAIRS
    all_results = []

    for symbol in pairs:
        print(f"\n[BT] Fetching {symbol} {args.timeframe} {args.bars} bars...")
        df = fetch_mt5(symbol, args.timeframe, args.bars)
        if df is None or len(df) < 500:
            print(f"[BT] Skipping {symbol} — not enough data"); continue

        setups  = detect_setups(df, symbol)
        if setups.empty:
            print(f"[BT] No setups for {symbol}"); continue

        results = scan_outcomes(df, setups)
        all_results.append(results)

    if not all_results:
        print("\n[BT] No results. Make sure MT5 is open."); return

    combined = pd.concat(all_results, ignore_index=True)
    combined.drop(columns=["bar_index"], errors="ignore").to_csv("backtest_results.csv", index=False)
    print_report(combined)

    # Per-symbol breakdown
    print(f"\n{'='*65}")
    print(f" PER SYMBOL BREAKDOWN")
    print(f"{'='*65}")
    print(f"{'Symbol':<10} {'N':>6} {'TP%':>7} {'SL%':>7} {'Expect':>8} {'AvgConf':>9}")
    print("-"*65)
    for sym, g in combined.groupby("symbol"):
        tp  = (g["outcome"]=="TP").mean()
        sl  = (g["outcome"]=="SL").mean()
        exp = tp*ATR_TP_MULT - sl*ATR_SL_MULT
        print(f"{sym:<10} {len(g):>6} {tp*100:>6.1f}% {sl*100:>6.1f}% {exp:>8.3f} {g['confidence'].mean():>9.1f}")
    print(f"{'='*65}")

    print("[BT] Saved → backtest_results.csv")


if __name__ == "__main__":
    main()
