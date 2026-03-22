"""
Diagnostic — check what the indicators actually look like on real data.
Run this before tuning thresholds.
"""
import numpy as np
import pandas as pd
from dotenv import load_dotenv
load_dotenv()

from data_fetcher import fetch_mt5
from engine import Config
from backtest import vec_atr, vec_rolling_pct_rank

cfg = Config
symbol = "GBPJPY"
bars   = 10000

print(f"Fetching {symbol} M1 {bars} bars...")
df = fetch_mt5(symbol, "M1", bars)
print(f"Got {len(df)} bars\n")

h = df["high"].values
l = df["low"].values
c = df["close"].values
o = df["open"].values
v = df["tick_volume"].values

atr     = vec_atr(h, l, c, cfg.ATR_PERIOD)
returns = pd.Series(c).pct_change().values
std_ser = pd.Series(returns).rolling(cfg.ATR_PERIOD).std().values
atr_pct = vec_rolling_pct_rank(atr,     cfg.ROLLING_WINDOW)
std_pct = vec_rolling_pct_rank(std_ser, cfg.ROLLING_WINDOW)

compressed = (atr_pct < cfg.COMP_PERCENTILE) & (std_pct < cfg.COMP_PERCENTILE)
comp_count = pd.Series(compressed.astype(int)).rolling(cfg.COMP_MIN_CANDLES).sum().values
in_comp    = comp_count >= cfg.COMP_MIN_CANDLES

roll_h    = pd.Series(h).rolling(cfg.COMP_MIN_CANDLES).max().shift(1).values
roll_l    = pd.Series(l).rolling(cfg.COMP_MIN_CANDLES).min().shift(1).values
vol_mean  = pd.Series(v).rolling(cfg.VOL_MEAN_PERIOD).mean().values
vol_ratio = np.where(vol_mean > 0, v / vol_mean, 0.0)

bull_break  = (c > roll_h) & in_comp & (vol_ratio >= cfg.VOL_SPIKE_MULT)
bear_break  = (c < roll_l) & in_comp & (vol_ratio >= cfg.VOL_SPIKE_MULT)
expansion   = bull_break | bear_break
exp_no_vol  = ((c > roll_h) | (c < roll_l)) & in_comp

print("=" * 55)
print(" INDICATOR DIAGNOSTICS")
print("=" * 55)
print(f" ATR pct    min:{np.nanmin(atr_pct):.1f}  med:{np.nanmedian(atr_pct):.1f}  max:{np.nanmax(atr_pct):.1f}")
print(f" Std pct    min:{np.nanmin(std_pct):.1f}  med:{np.nanmedian(std_pct):.1f}  max:{np.nanmax(std_pct):.1f}")
print(f" Bars compressed (both < {cfg.COMP_PERCENTILE}): {compressed.sum()} ({compressed.mean()*100:.1f}%)")
print(f" Bars in_comp ({cfg.COMP_MIN_CANDLES} consecutive):  {in_comp.sum()} ({in_comp.mean()*100:.1f}%)")
print(f" Vol ratio  min:{np.nanmin(vol_ratio):.2f}  med:{np.nanmedian(vol_ratio):.2f}  max:{np.nanmax(vol_ratio):.2f}")
print(f" Vol spikes >= {cfg.VOL_SPIKE_MULT}x: {(vol_ratio >= cfg.VOL_SPIKE_MULT).sum()} ({(vol_ratio >= cfg.VOL_SPIKE_MULT).mean()*100:.1f}%)")
print(f" Expansions WITH vol:    {expansion.sum()}")
print(f" Expansions WITHOUT vol: {exp_no_vol.sum()}")
print("=" * 55)

if in_comp.sum() == 0:
    print("ISSUE: No compression at all -> raise COMP_PERCENTILE or lower COMP_MIN_CANDLES")
elif expansion.sum() == 0 and exp_no_vol.sum() > 0:
    print("ISSUE: Compression ok but vol filter too strict -> lower VOL_SPIKE_MULT")
elif exp_no_vol.sum() == 0:
    print("ISSUE: Compression found but no breakouts -> range detection issue")
else:
    print(f"OK: {expansion.sum()} valid expansions")
