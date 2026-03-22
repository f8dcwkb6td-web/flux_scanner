"""
Signal Intelligence Engine
==========================
Core detection modules: compression, expansion, traps, confidence scoring.
Includes non-standard microstructure layers (order flow proxy, sweep/reverse,
session weighting, volatility regime tagging).
"""

import numpy as np
import pandas as pd
from datetime import datetime, timezone
from dataclasses import dataclass, field, asdict
from typing import Optional
import bisect


# ─── CONFIG ───────────────────────────────────────────────────────────────────

class Config:
    # Compression
    ATR_PERIOD         = 14
    COMP_PERCENTILE    = 20        # ATR/StdDev below this → compressed
    COMP_MIN_CANDLES   = 10        # must persist this long
    ROLLING_WINDOW     = 100       # percentile lookback

    # Expansion
    VOL_SPIKE_MULT     = 1.2       # tick volume vs rolling mean
    VOL_MEAN_PERIOD    = 20

    # Trap detection
    WICK_BODY_RATIO    = 2.0       # wick > body * this → potential trap
    TRAP_LOOKBACK      = 5         # candles to confirm close back inside

    # Confidence thresholds
    MIN_CONFIDENCE     = 70.0
    MAX_CONFIDENCE     = 90.0   # 90+ underperforms in backtest — noise territory
    WEIGHTS = {
        "compression":  0.25,
        "expansion":    0.25,
        "volume":       0.20,
        "trap":         0.20,
        "spread":       0.10,
    }

    # Session hours UTC
    LONDON_OPEN  = 7
    LONDON_CLOSE = 11
    NY_OPEN      = 13
    NY_CLOSE     = 17
    OVERLAP_BONUS    = 5.0   # confidence points
    ASIAN_PENALTY    = -5.0

    # Microstructure
    OFI_THRESHOLD    = 0.6   # order flow imbalance proxy threshold
    SWEEP_WICK_MULT  = 1.8   # wick/body to flag sweep candle

    # R:R
    ATR_SL_MULT  = 1.0
    ATR_TP_MULT  = 1.0


# ─── DATA STRUCTURES ──────────────────────────────────────────────────────────

@dataclass
class CompressionResult:
    detected: bool = False
    duration: int = 0
    strength: float = 0.0       # 0–1, higher = tighter compression
    atr_percentile: float = 0.0
    std_percentile: float = 0.0
    range_high: float = 0.0
    range_low: float = 0.0


@dataclass
class ExpansionResult:
    detected: bool = False
    direction: str = "none"     # bullish / bearish / none
    break_level: float = 0.0
    momentum_score: float = 0.0
    volume_confirmed: bool = False
    vol_ratio: float = 0.0


@dataclass
class TrapResult:
    detected: bool = False
    trap_type: str = "none"     # bull_trap / bear_trap / sweep_reverse / none
    severity: float = 0.0
    wick_ratio: float = 0.0


@dataclass
class MicrostructureResult:
    ofi_score: float = 0.0          # order flow imbalance proxy -1 to 1
    ofi_bullish: bool = False
    sweep_detected: bool = False
    sweep_direction: str = "none"   # up / down / none
    vol_regime: str = "NORMAL"      # LOW / NORMAL / HIGH
    atr_zscore: float = 0.0
    session: str = "ASIAN"          # LONDON / NY / OVERLAP / ASIAN
    session_weight: float = 1.0


@dataclass
class ConfidenceResult:
    score: float = 0.0
    tag: str = "REJECT"             # REJECT / MEDIUM / HIGH / EXTREME
    valid: bool = False
    signal: str = "FLAT"            # BUY / SELL / FLAT
    factor_scores: dict = field(default_factory=dict)


@dataclass
class FinalSignal:
    timestamp: str = ""
    symbol: str = ""
    signal: str = "FLAT"
    entry: float = 0.0
    stop_loss: float = 0.0
    take_profit: float = 0.0
    confidence: float = 0.0
    tag: str = "REJECT"
    compression: dict = field(default_factory=dict)
    expansion: dict = field(default_factory=dict)
    trap: dict = field(default_factory=dict)
    microstructure: dict = field(default_factory=dict)
    valid: bool = False


# ─── UTILITY ──────────────────────────────────────────────────────────────────

def _atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Wilder ATR using true range."""
    high, low, close = df["high"], df["low"], df["close"]
    prev_close = close.shift(1)
    tr = pd.concat([
        high - low,
        (high - prev_close).abs(),
        (low  - prev_close).abs()
    ], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()


def _expanding_percentile(series: pd.Series, window: int) -> pd.Series:
    """Rolling percentile rank using bisect (O(n log n)) — same pattern as vemr.py."""
    values = series.values
    result = np.full(len(values), np.nan)
    buf = []
    for i, v in enumerate(values):
        if np.isnan(v):
            continue
        if len(buf) >= window:
            # remove oldest
            old = values[i - window]
            if not np.isnan(old):
                idx = bisect.bisect_left(buf, old)
                if idx < len(buf) and buf[idx] == old:
                    buf.pop(idx)
        pos = bisect.bisect_left(buf, v)
        buf.insert(pos, v)
        if len(buf) > 1:
            result[i] = pos / (len(buf) - 1) * 100
        else:
            result[i] = 50.0
    return pd.Series(result, index=series.index)


# ─── MODULE A: VOLATILITY COMPRESSION ────────────────────────────────────────

def detect_compression(df: pd.DataFrame) -> CompressionResult:
    """
    Detects volatility compression via ATR percentile + return std percentile.
    Both must be below Config.COMP_PERCENTILE for Config.COMP_MIN_CANDLES consecutive bars.
    """
    cfg = Config
    result = CompressionResult()

    if len(df) < cfg.ATR_PERIOD + cfg.COMP_MIN_CANDLES:
        return result

    atr = _atr(df, cfg.ATR_PERIOD)
    returns = df["close"].pct_change()
    std_dev = returns.rolling(cfg.ATR_PERIOD).std()

    atr_pct = _expanding_percentile(atr, cfg.ROLLING_WINDOW)
    std_pct = _expanding_percentile(std_dev, cfg.ROLLING_WINDOW)

    # Check last N candles for persistent compression
    tail_atr = atr_pct.iloc[-cfg.COMP_MIN_CANDLES:]
    tail_std = std_pct.iloc[-cfg.COMP_MIN_CANDLES:]

    both_compressed = (tail_atr < cfg.COMP_PERCENTILE) & (tail_std < cfg.COMP_PERCENTILE)
    duration = int(both_compressed.sum())

    if duration < cfg.COMP_MIN_CANDLES:
        return result

    # Strength: how far below threshold (inverted, normalized to 0-1)
    avg_atr_pct = float(tail_atr.mean())
    avg_std_pct = float(tail_std.mean())
    strength = 1.0 - ((avg_atr_pct + avg_std_pct) / 2) / cfg.COMP_PERCENTILE
    strength = float(np.clip(strength, 0.0, 1.0))

    # Compression range — exclude current bar (iloc[-1]) so breakout comparison is valid
    comp_window = df.iloc[-cfg.COMP_MIN_CANDLES - 1:-1]
    range_high = float(comp_window["high"].max())
    range_low  = float(comp_window["low"].min())

    result.detected      = True
    result.duration      = int(both_compressed.values.sum())  # total consecutive at end
    result.strength      = round(strength, 4)
    result.atr_percentile = round(avg_atr_pct, 2)
    result.std_percentile = round(avg_std_pct, 2)
    result.range_high    = range_high
    result.range_low     = range_low

    return result


# ─── MODULE B: EXPANSION TRIGGER ─────────────────────────────────────────────

def detect_expansion(df: pd.DataFrame, comp: CompressionResult) -> ExpansionResult:
    """
    Detects breakout from compression range confirmed by volume spike.
    """
    cfg = Config
    result = ExpansionResult()

    if not comp.detected or len(df) < cfg.VOL_MEAN_PERIOD + 1:
        return result

    last = df.iloc[-1]
    vol_mean = df["tick_volume"].iloc[-cfg.VOL_MEAN_PERIOD - 1:-1].mean()
    vol_ratio = float(last["tick_volume"] / vol_mean) if vol_mean > 0 else 0.0
    vol_confirmed = vol_ratio >= cfg.VOL_SPIKE_MULT

    candle_range = last["high"] - last["low"]
    prev_range   = (df["high"] - df["low"]).iloc[-cfg.VOL_MEAN_PERIOD:-1].mean()
    range_expanded = candle_range > prev_range

    # FADE breakouts — mean reversion / liquidity trap logic
    # Price breaks UP   -> we SHORT (bearish)
    # Price breaks DOWN -> we LONG  (bullish)
    bullish_break = last["close"] < comp.range_low   # down break -> fade = LONG
    bearish_break = last["close"] > comp.range_high  # up break   -> fade = SHORT

    if not (bullish_break or bearish_break):
        return result

    direction = "bullish" if bullish_break else "bearish"
    break_level = comp.range_high if bullish_break else comp.range_low

    # Momentum score: normalized vol ratio + range expansion contribution
    vol_component   = min(vol_ratio / (cfg.VOL_SPIKE_MULT * 2), 1.0) * 0.6
    range_component = min(candle_range / max(prev_range, 1e-9), 2.0) / 2.0 * 0.4
    momentum_score  = round(vol_component + range_component, 4)

    result.detected        = True
    result.direction       = direction
    result.break_level     = round(break_level, 5)
    result.momentum_score  = momentum_score
    result.volume_confirmed = vol_confirmed
    result.vol_ratio       = round(vol_ratio, 3)

    return result


# ─── MODULE C: LIQUIDITY TRAP DETECTION ──────────────────────────────────────

def detect_trap(df: pd.DataFrame, comp: CompressionResult) -> TrapResult:
    """
    Detects liquidity traps: stop hunts (wick > body * ratio) and false breakouts
    (close re-enters range after break). Also flags sweep-and-reverse setups.
    """
    cfg = Config
    result = TrapResult()

    if len(df) < cfg.TRAP_LOOKBACK + 2:
        return result

    last = df.iloc[-1]
    body = abs(last["close"] - last["open"])
    upper_wick = last["high"] - max(last["close"], last["open"])
    lower_wick = min(last["close"], last["open"]) - last["low"]
    total_range = last["high"] - last["low"]

    wick_ratio = 0.0
    trap_type  = "none"
    severity   = 0.0

    # Stop hunt via wick
    if body > 0:
        upper_ratio = upper_wick / body
        lower_ratio = lower_wick / body

        if upper_ratio >= cfg.WICK_BODY_RATIO:
            trap_type  = "bull_trap"
            wick_ratio = round(upper_ratio, 3)
        elif lower_ratio >= cfg.WICK_BODY_RATIO:
            trap_type  = "bear_trap"
            wick_ratio = round(lower_ratio, 3)

    # False breakout: previous candle broke range, current candle closed back inside
    if comp.detected and trap_type == "none":
        prev = df.iloc[-2]
        broke_up   = prev["close"] > comp.range_high
        broke_down = prev["close"] < comp.range_low
        back_inside = comp.range_low <= last["close"] <= comp.range_high

        if broke_up and back_inside:
            trap_type = "bull_trap"
            severity  = 0.7
        elif broke_down and back_inside:
            trap_type = "bear_trap"
            severity  = 0.7

    # Sweep-and-reverse microstructure
    if trap_type != "none":
        # Severity based on wick proportion
        if wick_ratio > 0:
            severity = round(min(wick_ratio / (cfg.WICK_BODY_RATIO * 2), 1.0), 4)
        result.detected   = True
        result.trap_type  = trap_type
        result.severity   = severity
        result.wick_ratio = wick_ratio

    return result


# ─── MODULE D: MICROSTRUCTURE (NON-STANDARD) ─────────────────────────────────

def detect_microstructure(df: pd.DataFrame) -> MicrostructureResult:
    """
    Non-standard microstructure layers:
    1. Order Flow Imbalance (OFI) proxy — body direction ratio
    2. Sweep-and-reverse detection
    3. Volatility regime classification (ATR z-score)
    4. Session tagging with confidence weight
    """
    cfg = Config
    result = MicrostructureResult()

    if len(df) < 30:
        return result

    # --- 1. OFI Proxy ---
    # Delta proxy: (close - open) / (high - low), signed, rolling mean
    ranges = (df["high"] - df["low"]).replace(0, np.nan)
    delta_proxy = (df["close"] - df["open"]) / ranges   # -1 to +1
    ofi_score = float(delta_proxy.iloc[-10:].mean())    # rolling 10-bar mean
    result.ofi_score   = round(ofi_score, 4)
    result.ofi_bullish = ofi_score > cfg.OFI_THRESHOLD

    # --- 2. Sweep-and-Reverse ---
    # Candle N-1 makes new high/low (sweep), candle N closes opposite direction
    if len(df) >= 3:
        c1, c0 = df.iloc[-2], df.iloc[-1]
        lookback_high = df["high"].iloc[-20:-2].max()
        lookback_low  = df["low"].iloc[-20:-2].min()

        swept_high = c1["high"] > lookback_high
        swept_low  = c1["low"]  < lookback_low
        body1 = abs(c1["close"] - c1["open"])
        wick_up   = c1["high"] - max(c1["close"], c1["open"])
        wick_down = min(c1["close"], c1["open"]) - c1["low"]

        if swept_high and wick_up > body1 * cfg.SWEEP_WICK_MULT and c0["close"] < c0["open"]:
            result.sweep_detected  = True
            result.sweep_direction = "down"
        elif swept_low and wick_down > body1 * cfg.SWEEP_WICK_MULT and c0["close"] > c0["open"]:
            result.sweep_detected  = True
            result.sweep_direction = "up"

    # --- 3. Volatility Regime ---
    atr_series = _atr(df, cfg.ATR_PERIOD).dropna()
    if len(atr_series) >= 30:
        atr_mean = atr_series.iloc[-30:].mean()
        atr_std  = atr_series.iloc[-30:].std()
        current_atr = atr_series.iloc[-1]
        z = (current_atr - atr_mean) / atr_std if atr_std > 0 else 0.0
        result.atr_zscore = round(float(z), 3)
        if z < -1.0:
            result.vol_regime = "LOW"
        elif z > 1.0:
            result.vol_regime = "HIGH"
        else:
            result.vol_regime = "NORMAL"

    # --- 4. Session Tagging ---
    last_ts = df.index[-1]
    if hasattr(last_ts, "hour"):
        hour = last_ts.hour
    else:
        try:
            hour = pd.Timestamp(last_ts).hour
        except Exception:
            hour = 0

    if cfg.LONDON_OPEN <= hour < cfg.LONDON_CLOSE and cfg.NY_OPEN <= hour < cfg.NY_CLOSE:
        result.session = "OVERLAP"
        result.session_weight = 1.0
    elif cfg.LONDON_OPEN <= hour < cfg.LONDON_CLOSE:
        result.session = "LONDON"
        result.session_weight = 1.0
    elif cfg.NY_OPEN <= hour < cfg.NY_CLOSE:
        result.session = "NY"
        result.session_weight = 1.0
    else:
        result.session = "ASIAN"
        result.session_weight = 0.8

    return result


# ─── MODULE E: CONFIDENCE SCORING ────────────────────────────────────────────

def compute_confidence(
    comp:   CompressionResult,
    exp:    ExpansionResult,
    trap:   TrapResult,
    micro:  MicrostructureResult,
    spread: float = 0.0,
    avg_spread: float = 1.0,
) -> ConfidenceResult:
    """
    Weighted confidence score with microstructure session adjustment.
    """
    cfg = Config
    result = ConfidenceResult()
    factors = {}

    if not comp.detected or not exp.detected:
        result.signal = "FLAT"
        return result

    # --- Component scores (0–100) ---
    factors["compression"] = comp.strength * 100
    factors["expansion"]   = exp.momentum_score * 100
    factors["volume"]      = min(exp.vol_ratio / (cfg.VOL_SPIKE_MULT * 2), 1.0) * 100

    # Trap alignment: trap in opposite direction of signal → boost; same direction → penalty
    direction_bull = exp.direction == "bullish"
    if trap.detected:
        if (trap.trap_type == "bear_trap" and direction_bull) or \
           (trap.trap_type == "bull_trap" and not direction_bull):
            factors["trap"] = 80 + trap.severity * 20   # trap confirms our direction
        else:
            factors["trap"] = max(0, 40 - trap.severity * 40)  # trap against us
    else:
        factors["trap"] = 60   # neutral — no trap info

    # OFI alignment bonus
    ofi_aligned = (micro.ofi_bullish and direction_bull) or \
                  (not micro.ofi_bullish and not direction_bull)
    ofi_bonus = 10 if ofi_aligned else 0

    # Sweep-and-reverse alignment
    sweep_bonus = 0
    if micro.sweep_detected:
        if (micro.sweep_direction == "up" and direction_bull) or \
           (micro.sweep_direction == "down" and not direction_bull):
            sweep_bonus = 8

    # Spread score
    if avg_spread > 0:
        spread_ratio = spread / avg_spread
        factors["spread"] = max(0, (1 - (spread_ratio - 1)) * 100) if spread_ratio > 1 else 100
    else:
        factors["spread"] = 75

    # Weighted base score
    score = sum(factors[k] * cfg.WEIGHTS[k] for k in cfg.WEIGHTS)

    # Session adjustment
    if micro.session == "OVERLAP":
        score += cfg.OVERLAP_BONUS
    elif micro.session == "ASIAN":
        score += cfg.ASIAN_PENALTY

    # Microstructure bonuses (capped)
    score += ofi_bonus + sweep_bonus
    score = float(np.clip(score, 0, 100))

    # Determine tag
    # 90+ band underperforms in backtest (42.9% WR) — hard reject
    if score < cfg.MIN_CONFIDENCE or score >= cfg.MAX_CONFIDENCE:
        tag, valid = "REJECT", False
    elif score < 80:
        tag, valid = "MEDIUM", True
    elif score < 90:
        tag, valid = "HIGH", True
    else:
        tag, valid = "REJECT", False

    result.score         = round(score, 2)
    result.tag           = tag
    result.valid         = valid
    result.signal        = "BUY" if exp.direction == "bullish" else "SELL"
    result.factor_scores = {k: round(v, 2) for k, v in factors.items()}

    return result


# ─── MODULE F: FINAL SIGNAL ASSEMBLY ─────────────────────────────────────────

def build_signal(
    df: pd.DataFrame,
    symbol: str,
    spread: float = 0.0,
    avg_spread: float = 1.0,
) -> Optional[FinalSignal]:
    """
    Full pipeline: compression → expansion → trap → microstructure → confidence → signal.
    Returns None if signal is invalid.
    """
    cfg = Config

    comp  = detect_compression(df)
    exp   = detect_expansion(df, comp)
    trap  = detect_trap(df, comp)
    micro = detect_microstructure(df)
    conf  = compute_confidence(comp, exp, trap, micro, spread, avg_spread)

    if not conf.valid:
        return None

    # London session filter — backtest shows 44.8% TP (below breakeven), skip it
    if micro.session == "LONDON":
        return None

    atr_now = float(_atr(df, cfg.ATR_PERIOD).iloc[-1])
    entry   = float(df["close"].iloc[-1])

    if conf.signal == "BUY":
        sl = round(entry - atr_now * cfg.ATR_SL_MULT, 5)
        tp = round(entry + atr_now * cfg.ATR_TP_MULT, 5)
    else:
        sl = round(entry + atr_now * cfg.ATR_SL_MULT, 5)
        tp = round(entry - atr_now * cfg.ATR_TP_MULT, 5)

    ts = df.index[-1]
    if hasattr(ts, "isoformat"):
        ts_str = ts.isoformat()
    else:
        ts_str = str(ts)

    return FinalSignal(
        timestamp      = ts_str,
        symbol         = symbol,
        signal         = conf.signal,
        entry          = round(entry, 5),
        stop_loss      = sl,
        take_profit    = tp,
        confidence     = conf.score,
        tag            = conf.tag,
        compression    = asdict(comp),
        expansion      = asdict(exp),
        trap           = asdict(trap),
        microstructure = asdict(micro),
        valid          = True,
    )
