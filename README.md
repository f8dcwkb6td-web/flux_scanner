# Signal Intelligence Engine
**Real-time FX signal system — Volatility compression + microstructure**
Paid access only · $50/month

---

## Architecture

```
MT5 / CSV → engine.py → storage.py (Google Sheets)
                     ↓
               alerts.py (Discord + Telegram)
                     ↓
             dashboard.py (Streamlit Cloud)
```

---

## Files

| File | Purpose |
|---|---|
| `engine.py` | Core signal logic — compression, expansion, trap, microstructure, confidence |
| `data_fetcher.py` | MT5 fetch + CSV fallback |
| `storage.py` | Google Sheets append/read |
| `alerts.py` | Discord webhook + Telegram bot alerts |
| `main.py` | Main loop runner (deploy on PythonAnywhere) |
| `dashboard.py` | Streamlit Cloud dashboard |

---

## Signal Engine Layers

### Standard (spec)
- **Volatility Compression** — ATR(14) + return std, both below 20th percentile for ≥10 bars
- **Expansion Trigger** — breakout of compression range + volume spike (≥1.5x mean)
- **Liquidity Trap Detection** — wick/body ratio, false breakout re-entry
- **Confidence Scoring** — weighted composite (compression 25%, expansion 25%, volume 20%, trap 20%, spread 10%)

### Non-standard (microstructure addon)
- **Order Flow Imbalance Proxy** — rolling 10-bar delta-proxy (candle body / range), no tick data needed
- **Sweep-and-Reverse** — prior candle sweeps structural high/low with rejection wick, next candle reverses
- **Volatility Regime Tagging** — ATR z-score → LOW / NORMAL / HIGH regime label
- **Session Weighting** — London/NY = neutral, Overlap = +5 confidence, Asian = -5 confidence

### Confidence bands
| Score | Tag | Action |
|---|---|---|
| < 70 | REJECT | Dropped, no alert |
| 70–80 | MEDIUM | Alert sent |
| 80–90 | HIGH | Alert sent |
| 90+ | EXTREME | Alert + @role ping (Discord) |

---

## Setup

### 1. Install dependencies

```bash
pip install MetaTrader5 gspread google-auth requests pandas numpy streamlit
```

### 2. Environment variables

Copy `.env.example` → `.env` and fill in:

```
MT5_LOGIN=your_account_number
MT5_PASSWORD=your_password
MT5_SERVER=ICMarkets-Demo

GOOGLE_CREDENTIALS_JSON={"type":"service_account",...}
GSHEET_NAME=SignalIntelligence

DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/...
DISCORD_PING_ROLE_ID=123456789012345678

TELEGRAM_BOT_TOKEN=123456:ABC-...
TELEGRAM_CHANNEL_ID=-100123456789
```

### 3. Google Sheets setup

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a project → enable **Google Sheets API** + **Google Drive API**
3. Create a **Service Account** → download JSON key
4. Put the JSON content in `GOOGLE_CREDENTIALS_JSON`
5. The script will auto-create the spreadsheet and worksheet on first run

### 4. Discord webhook

1. Open your server → channel settings → **Integrations** → **Webhooks**
2. Create webhook → copy URL → set as `DISCORD_WEBHOOK_URL`
3. For `@role` pings on EXTREME: right-click your paid role → Copy ID → set as `DISCORD_PING_ROLE_ID`

### 5. Telegram bot

1. Message [@BotFather](https://t.me/BotFather) → `/newbot`
2. Copy the token → set as `TELEGRAM_BOT_TOKEN`
3. Add the bot to your paid channel → get channel ID (use [@userinfobot](https://t.me/userinfobot))
4. Set `TELEGRAM_CHANNEL_ID` (format: `-100xxxxxxxxxx`)

---

## Deployment

### Signal engine (main loop) — PythonAnywhere free tier

1. Upload files to PythonAnywhere
2. Set env vars in the bash console: `export DISCORD_WEBHOOK_URL=...`
3. Create a **Scheduled Task**: `python /home/yourname/signal_engine/main.py`
4. Or run always-on with a `while True` loop in a console session

> **Free tier limit**: PythonAnywhere free gives you one always-on task OR scheduled tasks.
> For always-on, run it in a tmux/screen session (available on free tier).

### Dashboard — Streamlit Cloud

1. Push all files to a GitHub repo
2. Go to [share.streamlit.io](https://share.streamlit.io/) → New app
3. Connect repo, set main file as `dashboard.py`
4. In **Secrets** (Settings → Secrets), add:
```toml
GOOGLE_CREDENTIALS_JSON = '{"type": "service_account", ...}'
GSHEET_NAME = "SignalIntelligence"
```

---

## Monetization (MVP — Manual)

### Access flow
1. Post Stripe payment link ($50/month) in public channel
2. User pays → you get notified by email
3. You manually:
   - Assign **Paid** role in Discord → grants channel access
   - Send Streamlit dashboard URL in DM

### Stripe setup
1. [stripe.com](https://stripe.com) → Products → Create a product
2. Set recurring price: $50/month
3. Copy the payment link
4. Post it in your public Discord/Telegram channel

### Later (not MVP)
- Stripe webhook → auto-role Discord bot
- Dashboard login tokens via Streamlit auth or simple URL token

---

## CSV Testing (no MT5)

Put test CSV files in a `data/` folder:
```
data/GBPJPY_M1.csv
data/EURUSD_M1.csv
```

Format:
```
time,open,high,low,close,tick_volume
1700000000,182.200,182.350,182.150,182.300,1250
...
```

The engine will auto-discover them.

---

## Future Upgrades (NOT building yet)

- MT5 auto-execution (direct trade entry on signal)
- ML confidence model (replace rule-based weights)
- Web dashboard with user auth + per-user token
- Performance analytics (win rate, R:R tracking, equity curve)
- Multi-tier pricing (Basic: M / Premium: EXTREME only)
