"""
FLUX SCANNER — Premium Dashboard
GBPJPY + EURJPY | 60% WR | +0.20R Expectancy
Decision support tool for discretionary FX traders
"""

import streamlit as st
import pandas as pd
import sqlite3
import os
from datetime import datetime, timezone

DB_PATH = os.getenv("DB_PATH", "signals.db")

st.set_page_config(
    page_title="FLUX SCANNER",
    page_icon="▲",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Archivo+Black&family=DM+Mono:wght@300;400;500&display=swap');

:root {
    --bg:       #04080f;
    --surface:  #080e1a;
    --surface2: #0c1525;
    --border:   #112240;
    --border2:  #1a3a6e;
    --amber:    #f5a623;
    --amber2:   #ffcc70;
    --green:    #00e5a0;
    --red:      #ff3b5c;
    --blue:     #3d9eff;
    --text:     #ccd6f6;
    --muted:    #4a6fa5;
    --dim:      #233554;
}

*, *::before, *::after { box-sizing: border-box; }

html, body, [class*="css"] {
    background: var(--bg) !important;
    color: var(--text) !important;
    font-family: 'DM Mono', monospace !important;
}

#MainMenu, footer, header { visibility: hidden; }
.block-container { padding: 0 !important; max-width: 100% !important; }
section[data-testid="stSidebar"] { display: none; }

body::before {
    content: '';
    position: fixed;
    top: 0; left: 0; right: 0; bottom: 0;
    background: repeating-linear-gradient(
        0deg, transparent, transparent 2px,
        rgba(0,0,0,0.06) 2px, rgba(0,0,0,0.06) 4px
    );
    pointer-events: none;
    z-index: 9999;
}

.topbar {
    background: var(--surface);
    border-bottom: 1px solid var(--border2);
    padding: 0.65rem 2rem;
    display: flex;
    justify-content: space-between;
    align-items: center;
    position: sticky;
    top: 0;
    z-index: 100;
}
.topbar-logo {
    font-family: 'Archivo Black', sans-serif;
    font-size: 1.1rem;
    letter-spacing: 0.25em;
    color: var(--amber);
    text-transform: uppercase;
}
.topbar-tag {
    font-size: 0.58rem;
    color: var(--muted);
    letter-spacing: 0.12em;
    text-transform: uppercase;
    margin-top: 2px;
}
.live-wrap { display:flex; align-items:center; gap:0.5rem; font-size:0.62rem; color:var(--green); letter-spacing:0.1em; }
.live-dot { width:6px;height:6px;border-radius:50%;background:var(--green);animation:pulse 1.5s infinite; }
@keyframes pulse { 0%,100%{opacity:1;transform:scale(1)} 50%{opacity:0.3;transform:scale(0.7)} }

.main-wrap { padding: 1.5rem 2rem; }

.stats-bar {
    display: grid;
    grid-template-columns: repeat(6, 1fr);
    gap: 1px;
    background: var(--border);
    border: 1px solid var(--border);
    border-radius: 6px;
    overflow: hidden;
    margin-bottom: 1.25rem;
}
.stat-cell {
    background: var(--surface);
    padding: 0.9rem 1rem;
    text-align: center;
}
.stat-label { font-size:0.52rem;color:var(--muted);letter-spacing:0.18em;text-transform:uppercase;display:block;margin-bottom:0.35rem; }
.stat-value { font-family:'Archivo Black',sans-serif;font-size:1.5rem;color:var(--amber);display:block;line-height:1; }
.stat-value.g { color:var(--green); }
.stat-value.b { color:var(--blue); }
.stat-value.r { color:var(--red); }
.stat-sub { font-size:0.5rem;color:var(--dim);display:block;margin-top:0.2rem; }

.bt-banner {
    background: linear-gradient(135deg, #060d1f, #0a1628);
    border: 1px solid var(--border2);
    border-left: 3px solid var(--amber);
    border-radius: 6px;
    padding: 0.85rem 1.5rem;
    margin-bottom: 1.25rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 1rem;
}
.bt-item { text-align:center; }
.bt-label { font-size:0.52rem;color:var(--muted);letter-spacing:0.15em;text-transform:uppercase;display:block; }
.bt-val { font-family:'Archivo Black',sans-serif;font-size:1rem;color:var(--amber2);display:block; }
.bt-val.g { color:var(--green); }
.bt-disc { font-size:0.52rem;color:var(--dim);letter-spacing:0.06em;text-align:right;flex:1;min-width:180px;line-height:1.6; }

.section-hdr { display:flex;align-items:center;gap:0.75rem;margin:1.25rem 0 0.9rem; }
.section-line { flex:1;height:1px;background:var(--border); }
.section-txt { font-size:0.58rem;color:var(--muted);letter-spacing:0.2em;text-transform:uppercase;white-space:nowrap; }

.cards-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(370px, 1fr));
    gap: 0.9rem;
    margin-bottom: 1.5rem;
}
.scard {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 1.15rem 1.25rem;
    position: relative;
    overflow: hidden;
    transition: border-color 0.2s, box-shadow 0.2s;
}
.scard::after {
    content:'';position:absolute;top:0;left:0;right:0;height:2px;
}
.scard.bear::after { background:linear-gradient(90deg,var(--red),transparent); }
.scard.bull::after { background:linear-gradient(90deg,var(--green),transparent); }
.scard:hover { border-color:var(--border2); box-shadow:0 4px 24px rgba(0,0,0,0.3); }

.scard-hdr { display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:0.9rem; }
.scard-pair { font-family:'Archivo Black',sans-serif;font-size:1.35rem;color:white;line-height:1; }
.scard-bias { font-size:0.57rem;letter-spacing:0.14em;text-transform:uppercase;margin-top:3px; }
.bear-txt { color:var(--red); }
.bull-txt { color:var(--green); }

.score-pill {
    font-family:'Archivo Black',sans-serif;font-size:0.72rem;
    padding:4px 11px;border-radius:20px;letter-spacing:0.06em;text-align:center;
}
.s-med  { background:rgba(245,166,35,0.1); color:var(--amber); border:1px solid rgba(245,166,35,0.25); }
.s-high { background:rgba(61,158,255,0.1); color:var(--blue);  border:1px solid rgba(61,158,255,0.25); }

.levels {
    display:grid;grid-template-columns:repeat(3,1fr);
    gap:2px;margin-bottom:0.8rem;
    background:var(--border);border-radius:5px;overflow:hidden;
}
.lbox { background:var(--surface2);padding:0.55rem 0.7rem;text-align:center; }
.llbl { font-size:0.48rem;color:var(--muted);letter-spacing:0.14em;text-transform:uppercase;display:block; }
.lval { font-size:0.82rem;font-weight:500;color:white;display:block;margin-top:2px; }
.lval.e { color:var(--amber2); }
.lval.s { color:var(--red); }
.lval.t { color:var(--green); }

.tags { display:flex;flex-wrap:wrap;gap:3px;margin-top:0.65rem; }
.tag { font-size:0.52rem;padding:2px 7px;border-radius:3px;letter-spacing:0.09em;text-transform:uppercase;border:1px solid var(--border);color:var(--muted); }
.tag.g { border-color:rgba(0,229,160,0.3);color:var(--green);background:rgba(0,229,160,0.04); }
.tag.w { border-color:rgba(245,166,35,0.3);color:var(--amber);background:rgba(245,166,35,0.04); }

.scard-ts { font-size:0.5rem;color:var(--dim);margin-top:0.65rem;letter-spacing:0.07em; }

.empty-state {
    text-align:center;padding:4rem 2rem;color:var(--muted);
    font-size:0.7rem;letter-spacing:0.12em;line-height:2.8;
    border:1px dashed var(--border);border-radius:8px;
}

.bottom-grid {
    display:grid;grid-template-columns:1fr 1fr 1fr;
    gap:0.9rem;margin-bottom:1.5rem;
}
.panel {
    background:var(--surface);border:1px solid var(--border);
    border-radius:8px;padding:1.15rem 1.25rem;
}
.ptitle {
    font-size:0.55rem;color:var(--muted);letter-spacing:0.18em;
    text-transform:uppercase;margin-bottom:0.9rem;
    padding-bottom:0.5rem;border-bottom:1px solid var(--border);
}
.prow {
    display:flex;justify-content:space-between;align-items:center;
    padding:0.38rem 0;border-bottom:1px solid rgba(17,34,64,0.4);
    font-size:0.68rem;
}
.prow:last-child { border-bottom:none; }
.plbl { color:var(--text); }
.pval { color:var(--amber2);font-weight:500; }
.pval.g { color:var(--green); }
.pval.r { color:var(--red); }

.bar-row { display:flex;align-items:center;gap:0.7rem;padding:0.28rem 0;font-size:0.62rem; }
.bar-lbl { color:var(--muted);width:55px;text-align:right;flex-shrink:0; }
.bar-track { flex:1;height:5px;background:var(--dim);border-radius:3px;overflow:hidden; }
.bar-fill { height:100%;border-radius:3px; }
.bar-fill.a { background:var(--amber); }
.bar-fill.g { background:var(--green); }
.bar-fill.b { background:var(--blue); }
.bar-pct { color:var(--text);width:38px;flex-shrink:0;font-size:0.62rem; }

.footer {
    border-top:1px solid var(--border);padding:0.9rem 2rem;
    display:flex;justify-content:space-between;align-items:center;
    font-size:0.5rem;color:var(--dim);letter-spacing:0.1em;text-transform:uppercase;
}
</style>
""", unsafe_allow_html=True)

# ─── DATA ─────────────────────────────────────────────────────────────────────

@st.cache_data(ttl=30)
def load_data():
    if not os.path.exists(DB_PATH):
        return pd.DataFrame()
    try:
        conn = sqlite3.connect(DB_PATH)
        df   = pd.read_sql_query("SELECT * FROM signals ORDER BY id DESC LIMIT 500", conn)
        conn.close()
        df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce", utc=True)
        for col in ["entry","stop_loss","take_profit","confidence",
                    "comp_strength","ofi_score","comp_duration",
                    "comp_range_high","comp_range_low"]:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")
        return df
    except:
        return pd.DataFrame()

df_raw = load_data()
now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d  %H:%M  UTC")

# ─── TOP BAR ──────────────────────────────────────────────────────────────────

st.markdown(f"""
<div class="topbar">
  <div>
    <div class="topbar-logo">▲ FLUX SCANNER</div>
    <div class="topbar-tag">FX Volatility &amp; Microstructure · Decision Support Tool · Not Financial Advice</div>
  </div>
  <div style="display:flex;align-items:center;gap:2.5rem;">
    <div>
      <div class="topbar-tag">Instruments</div>
      <div style="font-size:0.78rem;color:var(--amber2);font-weight:500;margin-top:2px;">GBPJPY &nbsp;·&nbsp; EURJPY</div>
    </div>
    <div>
      <div class="topbar-tag">Scan Cycle</div>
      <div style="font-size:0.78rem;color:var(--text);margin-top:2px;">60 seconds</div>
    </div>
    <div class="live-wrap">
      <div class="live-dot"></div>
      LIVE &nbsp;·&nbsp; {now_utc}
    </div>
  </div>
</div>
<div class="main-wrap">
""", unsafe_allow_html=True)

# ─── BACKTEST BANNER ──────────────────────────────────────────────────────────

st.markdown("""
<div class="bt-banner">
  <div class="bt-item"><span class="bt-label">Backtest Win Rate</span><span class="bt-val g">60.0%</span></div>
  <div class="bt-item"><span class="bt-label">Expectancy</span><span class="bt-val g">+0.20R / setup</span></div>
  <div class="bt-item"><span class="bt-label">R:R</span><span class="bt-val">1 : 1</span></div>
  <div class="bt-item"><span class="bt-label">Setups Tested</span><span class="bt-val">608</span></div>
  <div class="bt-item"><span class="bt-label">Avg / Day</span><span class="bt-val">~4 setups</span></div>
  <div class="bt-item"><span class="bt-label">Score Range</span><span class="bt-val">70 – 90</span></div>
  <div class="bt-item"><span class="bt-label">Active Sessions</span><span class="bt-val">Asian · NY</span></div>
  <div class="bt-disc">
    Historical backtest on M1 data · London session excluded (below-breakeven historically)<br>
    Past results do not guarantee future performance · This tool shows conditions, not instructions
  </div>
</div>
""", unsafe_allow_html=True)

# ─── LIVE STATS BAR ───────────────────────────────────────────────────────────

total   = len(df_raw)
avg_c   = df_raw["confidence"].mean() if total else 0
today_n = 0
bull_n  = bear_n = 0

if total and "timestamp" in df_raw.columns:
    today    = pd.Timestamp.now(tz="UTC").date()
    today_n  = len(df_raw[df_raw["timestamp"].dt.date == today])
if total and "exp_direction" in df_raw.columns:
    bull_n = len(df_raw[df_raw["exp_direction"] == "bullish"])
    bear_n = len(df_raw[df_raw["exp_direction"] == "bearish"])

st.markdown(f"""
<div class="stats-bar">
  <div class="stat-cell">
    <span class="stat-label">Total Setups</span>
    <span class="stat-value">{total}</span>
    <span class="stat-sub">all time</span>
  </div>
  <div class="stat-cell">
    <span class="stat-label">Today</span>
    <span class="stat-value b">{today_n}</span>
    <span class="stat-sub">setups fired</span>
  </div>
  <div class="stat-cell">
    <span class="stat-label">Avg Score</span>
    <span class="stat-value">{avg_c:.0f}</span>
    <span class="stat-sub">live confidence</span>
  </div>
  <div class="stat-cell">
    <span class="stat-label">Fade Long</span>
    <span class="stat-value r">{bear_n}</span>
    <span class="stat-sub">bearish setups</span>
  </div>
  <div class="stat-cell">
    <span class="stat-label">Fade Short</span>
    <span class="stat-value g">{bull_n}</span>
    <span class="stat-sub">bullish setups</span>
  </div>
  <div class="stat-cell">
    <span class="stat-label">Engine</span>
    <span class="stat-value g" style="font-size:0.85rem;">ACTIVE</span>
    <span class="stat-sub">scanning now</span>
  </div>
</div>
""", unsafe_allow_html=True)

# ─── FILTERS ──────────────────────────────────────────────────────────────────

fc1, fc2, fc3, fc4 = st.columns([1, 1, 1, 2])
with fc1:
    sym_f = st.selectbox("Pair", ["ALL","GBPJPY","EURJPY"], label_visibility="collapsed")
with fc2:
    dir_f = st.selectbox("Bias", ["ALL","bearish","bullish"], label_visibility="collapsed")
with fc3:
    ses_f = st.selectbox("Session", ["ALL","ASIAN","NY"], label_visibility="collapsed")
with fc4:
    conf_min = st.slider("Min Score", 70, 89, 70, label_visibility="collapsed")

fdf = df_raw.copy() if not df_raw.empty else pd.DataFrame()
if not fdf.empty:
    if sym_f != "ALL" and "symbol" in fdf.columns:
        fdf = fdf[fdf["symbol"] == sym_f]
    if dir_f != "ALL" and "exp_direction" in fdf.columns:
        fdf = fdf[fdf["exp_direction"] == dir_f]
    if ses_f != "ALL" and "session" in fdf.columns:
        fdf = fdf[fdf["session"] == ses_f]
    if "confidence" in fdf.columns:
        fdf = fdf[fdf["confidence"] >= conf_min]

# ─── SETUP CARDS ──────────────────────────────────────────────────────────────

st.markdown("""
<div class="section-hdr">
  <div class="section-line"></div>
  <div class="section-txt">▲ Setup Feed</div>
  <div class="section-line"></div>
</div>
""", unsafe_allow_html=True)

def fmt(v, d=5):
    try: return f"{float(v):.{d}f}"
    except: return str(v)

if fdf.empty:
    st.markdown("""
    <div class="empty-state">
      ◈<br>NO SETUPS MATCH CURRENT FILTERS<br>
      <span style="font-size:0.58rem;color:var(--dim);">
        Engine scans every 60s · Make sure main.py is running
      </span>
    </div>
    """, unsafe_allow_html=True)
else:
    html = '<div class="cards-grid">'
    for _, row in fdf.head(20).iterrows():
        direction = str(row.get("exp_direction","bearish"))
        symbol    = str(row.get("symbol","—"))
        score     = float(row.get("confidence",0) or 0)
        session   = str(row.get("session","—"))
        regime    = str(row.get("vol_regime","—"))
        ts        = row.get("timestamp")
        ts_str    = ts.strftime("%Y-%m-%d %H:%M UTC") if pd.notnull(ts) else "—"
        entry     = row.get("entry","—")
        sl        = row.get("stop_loss","—")
        tp        = row.get("take_profit","—")
        r_high    = row.get("comp_range_high","—")
        r_low     = row.get("comp_range_low","—")
        dur       = int(row.get("comp_duration",0) or 0)
        ofi       = float(row.get("ofi_score",0) or 0)
        sweep     = bool(row.get("sweep_detected",0))
        trap_t    = str(row.get("trap_type","none") or "none")

        card_cls  = "bear" if direction == "bearish" else "bull"
        bias_cls  = "bear-txt" if direction == "bearish" else "bull-txt"
        bias_lbl  = "FADE UP · SHORT BIAS" if direction == "bearish" else "FADE DOWN · LONG BIAS"
        arrow     = "↓" if direction == "bearish" else "↑"
        sc_cls    = "s-high" if score >= 80 else "s-med"
        sc_lbl    = "HIGH" if score >= 80 else "MED"

        ofi_ok    = (ofi < -0.1 and direction=="bearish") or (ofi > 0.1 and direction=="bullish")

        tags  = f'<span class="tag g">{dur}bar coil</span>'
        tags += f'<span class="tag {"g" if ofi_ok else "w"}">OFI {"aligned" if ofi_ok else "mixed"}</span>'
        if sweep: tags += '<span class="tag g">sweep+rev</span>'
        if trap_t and trap_t != "none":
            tags += f'<span class="tag w">{trap_t.replace("_"," ")}</span>'
        ses_map = {"ASIAN":"🌏 Asian","NY":"🗽 NY","OVERLAP":"⚡ Overlap"}
        reg_map = {"LOW":"🧊 Low vol","NORMAL":"📊 Normal","HIGH":"🔥 High vol"}
        tags += f'<span class="tag">{ses_map.get(session,session)}</span>'
        tags += f'<span class="tag">{reg_map.get(regime,regime)}</span>'

        html += f"""
        <div class="scard {card_cls}">
          <div class="scard-hdr">
            <div>
              <div class="scard-pair">{symbol} <span style="font-size:0.95rem">{arrow}</span></div>
              <div class="scard-bias {bias_cls}">{bias_lbl}</div>
            </div>
            <div style="text-align:right">
              <div class="score-pill {sc_cls}">{sc_lbl} &nbsp;{score:.0f}</div>
              <div style="font-size:0.5rem;color:var(--muted);margin-top:4px">{ts_str}</div>
            </div>
          </div>
          <div class="levels">
            <div class="lbox"><span class="llbl">Range High</span><span class="lval">{fmt(r_high)}</span></div>
            <div class="lbox"><span class="llbl">Break Level</span><span class="lval e">{fmt(entry)}</span></div>
            <div class="lbox"><span class="llbl">Range Low</span><span class="lval">{fmt(r_low)}</span></div>
            <div class="lbox"><span class="llbl">ATR SL Ref</span><span class="lval s">{fmt(sl)}</span></div>
            <div class="lbox"><span class="llbl">Score</span><span class="lval e">{score:.0f}/90</span></div>
            <div class="lbox"><span class="llbl">ATR TP Ref</span><span class="lval t">{fmt(tp)}</span></div>
          </div>
          <div class="tags">{tags}</div>
          <div class="scard-ts">FLUX · {symbol} · {ts_str}</div>
        </div>"""

    html += '</div>'
    st.markdown(html, unsafe_allow_html=True)

# ─── BOTTOM PANELS ────────────────────────────────────────────────────────────

st.markdown("""
<div class="section-hdr">
  <div class="section-line"></div>
  <div class="section-txt">◈ Performance Reference</div>
  <div class="section-line"></div>
</div>
<div class="bottom-grid">
  <div class="panel">
    <div class="ptitle">Backtest Summary · Historical</div>
    <div class="prow"><span class="plbl">Win Rate</span><span class="pval g">60.0%</span></div>
    <div class="prow"><span class="plbl">Loss Rate</span><span class="pval r">40.0%</span></div>
    <div class="prow"><span class="plbl">Expectancy</span><span class="pval g">+0.20R / setup</span></div>
    <div class="prow"><span class="plbl">Total Setups Tested</span><span class="pval">608</span></div>
    <div class="prow"><span class="plbl">R:R</span><span class="pval">1 : 1</span></div>
    <div class="prow"><span class="plbl">Avg Setups / Day</span><span class="pval">~4</span></div>
    <div class="prow"><span class="plbl">Score Filter</span><span class="pval">70 – 90</span></div>
    <div class="prow"><span class="plbl">Excluded Session</span><span class="pval r">London</span></div>
  </div>
  <div class="panel">
    <div class="ptitle">Win Rate by Symbol</div>
    <div class="bar-row"><span class="bar-lbl">GBPJPY</span><div class="bar-track"><div class="bar-fill a" style="width:59.4%"></div></div><span class="bar-pct">59.4%</span></div>
    <div class="bar-row"><span class="bar-lbl">EURJPY</span><div class="bar-track"><div class="bar-fill g" style="width:60.6%"></div></div><span class="bar-pct">60.6%</span></div>
    <div class="ptitle" style="margin-top:1rem">Win Rate by Direction</div>
    <div class="bar-row"><span class="bar-lbl">Bearish</span><div class="bar-track"><div class="bar-fill a" style="width:60.3%"></div></div><span class="bar-pct">60.3%</span></div>
    <div class="bar-row"><span class="bar-lbl">Bullish</span><div class="bar-track"><div class="bar-fill b" style="width:57.7%"></div></div><span class="bar-pct">57.7%</span></div>
    <div class="ptitle" style="margin-top:1rem">Win Rate by Session</div>
    <div class="bar-row"><span class="bar-lbl">Asian</span><div class="bar-track"><div class="bar-fill g" style="width:60.8%"></div></div><span class="bar-pct">60.8%</span></div>
    <div class="bar-row"><span class="bar-lbl">NY</span><div class="bar-track"><div class="bar-fill a" style="width:56.2%"></div></div><span class="bar-pct">56.2%</span></div>
    <div class="bar-row"><span class="bar-lbl">London</span><div class="bar-track"><div class="bar-fill" style="width:44.8%;background:var(--red)"></div></div><span class="bar-pct" style="color:var(--red)">44.8%</span></div>
  </div>
  <div class="panel">
    <div class="ptitle">How Flux Scanner Works</div>
    <div style="font-size:0.66rem;color:var(--text);line-height:2.1;letter-spacing:0.02em;">
      <span style="color:var(--amber);">01</span> &nbsp;Scans GBPJPY + EURJPY every 60 seconds<br>
      <span style="color:var(--amber);">02</span> &nbsp;Detects ATR + StdDev compression below 20th percentile<br>
      <span style="color:var(--amber);">03</span> &nbsp;Flags breakouts from compression range<br>
      <span style="color:var(--amber);">04</span> &nbsp;Applies 5-factor confidence score (0–100)<br>
      <span style="color:var(--amber);">05</span> &nbsp;Alerts only on scores 70–90, Asian + NY only<br>
      <span style="color:var(--amber);">06</span> &nbsp;Delivers setup to Discord + Telegram instantly<br>
      <br>
      <span style="color:var(--dim);font-size:0.57rem;line-height:1.8;">
      ATR SL/TP reference levels are starting points only.<br>
      Apply your own analysis. This tool shows conditions —<br>
      not trade instructions. All decisions are your own.
      </span>
    </div>
  </div>
</div>
""", unsafe_allow_html=True)

# ─── LIVE DISTRIBUTION ────────────────────────────────────────────────────────

if not df_raw.empty and "confidence" in df_raw.columns and len(df_raw) > 5:
    st.markdown("""
    <div class="section-hdr">
      <div class="section-line"></div>
      <div class="section-txt">◈ Live Data</div>
      <div class="section-line"></div>
    </div>
    """, unsafe_allow_html=True)
    ca, cb = st.columns(2)
    with ca:
        bins = pd.cut(df_raw["confidence"], bins=[70,75,80,85,90],
                      labels=["70–75","75–80","80–85","85–90"])
        st.bar_chart(bins.value_counts().sort_index(), color="#f5a623", use_container_width=True)
    with cb:
        if "session" in df_raw.columns:
            st.bar_chart(df_raw["session"].value_counts(), color="#00e5a0", use_container_width=True)

# ─── FOOTER ───────────────────────────────────────────────────────────────────

st.markdown("""
<div class="footer">
  <span>FLUX SCANNER · GBPJPY · EURJPY</span>
  <span>CONDITIONS ALERT TOOL · NOT A SIGNAL SERVICE · NOT FINANCIAL ADVICE</span>
  <span>PAST PERFORMANCE ≠ FUTURE RESULTS</span>
</div>
</div>
""", unsafe_allow_html=True)

with st.sidebar:
    if st.button("↺ Refresh"):
        st.cache_data.clear()
        st.rerun()
