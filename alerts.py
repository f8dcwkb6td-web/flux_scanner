"""
Alert Bots — Discord + Telegram (Decision Support Framing)
===========================================================
Alerts frame setups as CONDITIONS, not instructions.
"GBPJPY compression breaking into London — your call" not "BUY NOW"
"""

import os
import requests
from dataclasses import asdict

# ─── CONFIG ───────────────────────────────────────────────────────────────────

DISCORD_WEBHOOK_URL  = os.getenv("DISCORD_WEBHOOK_URL", "")
TELEGRAM_BOT_TOKEN   = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHANNEL_ID  = os.getenv("TELEGRAM_CHANNEL_ID", "")
DISCORD_PING_ROLE_ID = os.getenv("DISCORD_PING_ROLE_ID", "")

# ─── LABEL MAPS ───────────────────────────────────────────────────────────────

REGIME_LABEL = {
    "LOW":    ("🧊", "Volatility is compressed — expect a coil or fakeout"),
    "NORMAL": ("📊", "Volatility is normal — standard read"),
    "HIGH":   ("🔥", "Volatility is elevated — wider moves, wider stops"),
}

SESSION_LABEL = {
    "LONDON":  ("🇬🇧", "London open — highest probability window"),
    "NY":      ("🗽",   "New York session — strong continuation odds"),
    "OVERLAP": ("⚡",   "London/NY overlap — peak liquidity"),
    "ASIAN":   ("🌏",   "Asian session — lower probability, use caution"),
}

TAG_LABEL = {
    "MEDIUM":  ("🟡", "MODERATE SETUP"),
    "HIGH":    ("🟠", "STRONG SETUP"),
    "EXTREME": ("🔴", "PRIME SETUP"),
}

DIRECTION_CONTEXT = {
    "bullish": ("📈", "Bullish bias", "Price broke above compression — buyers active"),
    "bearish": ("📉", "Bearish bias", "Price broke below compression — sellers active"),
}


def _compression_label(strength: float, duration: int) -> str:
    if strength > 0.8:
        return f"Very tight ({duration} bars) — coiled spring"
    elif strength > 0.6:
        return f"Moderate ({duration} bars) — building pressure"
    else:
        return f"Mild ({duration} bars) — early stage"


def _trap_label(trap: dict) -> str:
    if not trap.get("detected"):
        return "✅  No trap detected"
    t = trap.get("trap_type", "").replace("_", " ").title()
    sev = trap.get("severity", 0)
    if sev > 0.7:
        return f"⚠️  {t} — high severity, possible fake move"
    else:
        return f"⚠️  {t} — mild, monitor closely"


def _ofi_label(ofi_score: float, direction: str) -> str:
    bullish_dir = direction == "bullish"
    aligned = (ofi_score > 0.1 and bullish_dir) or (ofi_score < -0.1 and not bullish_dir)
    if aligned:
        return f"✅  Order flow aligns with bias ({ofi_score:+.3f})"
    else:
        return f"⚠️  Order flow diverges from bias ({ofi_score:+.3f}) — check before entering"


def _sweep_label(micro: dict) -> str:
    if not micro.get("sweep_detected"):
        return ""
    direction = micro.get("sweep_direction", "")
    label = "above" if direction == "down" else "below"
    return f"⚡  Sweep-and-reverse: price swept {label} structure and rejected — adds conviction"


# ─── DISCORD FORMAT ───────────────────────────────────────────────────────────

def format_discord(signal) -> str:
    d     = asdict(signal) if hasattr(signal, "__dataclass_fields__") else signal
    comp  = d.get("compression", {})
    exp   = d.get("expansion", {})
    trap  = d.get("trap", {})
    micro = d.get("microstructure", {})

    direction   = exp.get("direction", "bullish")
    tag         = d.get("tag", "MEDIUM")
    regime      = micro.get("vol_regime", "NORMAL")
    session     = micro.get("session", "ASIAN")
    confidence  = d.get("confidence", 0)

    dir_emoji, dir_label, dir_desc = DIRECTION_CONTEXT.get(direction, ("📊", "Neutral", ""))
    tag_emoji, tag_label           = TAG_LABEL.get(tag, ("🟡", "MODERATE SETUP"))
    reg_emoji, reg_desc            = REGIME_LABEL.get(regime, ("📊", ""))
    ses_emoji, ses_desc            = SESSION_LABEL.get(session, ("🌐", ""))

    ping = f"<@&{DISCORD_PING_ROLE_ID}> " if tag == "EXTREME" and DISCORD_PING_ROLE_ID else ""

    comp_label  = _compression_label(comp.get("strength", 0), comp.get("duration", 0))
    trap_label  = _trap_label(trap)
    ofi_label   = _ofi_label(micro.get("ofi_score", 0), direction)
    sweep_label = _sweep_label(micro)

    lines = [
        f"{ping}{tag_emoji} **{tag_label}** — {d['symbol']}",
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━",
        f"{dir_emoji}  **{dir_label}** — {dir_desc}",
        f"",
        f"**Levels to watch**",
        f"```",
        f"Range High : {comp.get('range_high', '—')}",
        f"Break Level: {d.get('entry', '—')}",
        f"Range Low  : {comp.get('range_low', '—')}",
        f"ATR SL ref : {d.get('stop_loss', '—')}",
        f"ATR TP ref : {d.get('take_profit', '—')}",
        f"```",
        f"",
        f"**Conditions**",
        f"📐  Compression: {comp_label}",
        f"{trap_label}",
        f"{ofi_label}",
    ]

    if sweep_label:
        lines.append(sweep_label)

    lines += [
        f"",
        f"**Context**",
        f"{reg_emoji}  {reg_desc}",
        f"{ses_emoji}  {ses_desc}",
        f"",
        f"**Setup score: {confidence:.0f}/90** · BT win rate: 60% · +0.20R expect — *Conditions alert. Your trade, your call.*",
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━",
        f"`{d.get('timestamp', '')}`",
    ]

    return "\n".join(lines)


# ─── TELEGRAM FORMAT ──────────────────────────────────────────────────────────

def format_telegram(signal) -> str:
    d     = asdict(signal) if hasattr(signal, "__dataclass_fields__") else signal
    comp  = d.get("compression", {})
    exp   = d.get("expansion", {})
    trap  = d.get("trap", {})
    micro = d.get("microstructure", {})

    direction  = exp.get("direction", "bullish")
    tag        = d.get("tag", "MEDIUM")
    regime     = micro.get("vol_regime", "NORMAL")
    session    = micro.get("session", "ASIAN")
    confidence = d.get("confidence", 0)

    dir_emoji, dir_label, dir_desc = DIRECTION_CONTEXT.get(direction, ("📊", "Neutral", ""))
    tag_emoji, tag_label           = TAG_LABEL.get(tag, ("🟡", "MODERATE SETUP"))
    reg_emoji, reg_desc            = REGIME_LABEL.get(regime, ("📊", ""))
    ses_emoji, ses_desc            = SESSION_LABEL.get(session, ("🌐", ""))

    comp_label  = _compression_label(comp.get("strength", 0), comp.get("duration", 0))
    trap_label  = _trap_label(trap)
    ofi_label   = _ofi_label(micro.get("ofi_score", 0), direction)
    sweep_label = _sweep_label(micro)

    lines = [
        f"{tag_emoji} <b>{tag_label} — {d['symbol']}</b>",
        f"━━━━━━━━━━━━━━━━━━━━",
        f"{dir_emoji} <b>{dir_label}</b>",
        f"<i>{dir_desc}</i>",
        f"",
        f"<b>Levels to watch</b>",
        f"<code>Range High : {comp.get('range_high','—')}</code>",
        f"<code>Break Level: {d.get('entry','—')}</code>",
        f"<code>Range Low  : {comp.get('range_low','—')}</code>",
        f"<code>ATR SL ref : {d.get('stop_loss','—')}</code>",
        f"<code>ATR TP ref : {d.get('take_profit','—')}</code>",
        f"",
        f"<b>Conditions</b>",
        f"📐 Compression: {comp_label}",
        f"{trap_label}",
        f"{ofi_label}",
    ]

    if sweep_label:
        lines.append(sweep_label)

    lines += [
        f"",
        f"{reg_emoji} {reg_desc}",
        f"{ses_emoji} {ses_desc}",
        f"",
        f"<b>Setup score: {confidence:.0f}/90</b> · BT 60% WR · +0.20R",
        f"<i>Conditions alert · GBPJPY &amp; EURJPY only · Your trade, your call.</i>",
        f"━━━━━━━━━━━━━━━━━━━━",
        f"<code>{d.get('timestamp','')}</code>",
    ]

    return "\n".join(lines)


# ─── SEND ─────────────────────────────────────────────────────────────────────

def send_discord(signal) -> bool:
    if not DISCORD_WEBHOOK_URL:
        return False
    msg = format_discord(signal)
    try:
        r = requests.post(
            DISCORD_WEBHOOK_URL,
            json={"content": msg, "username": "Flux Scanner", "avatar_url": ""},
            timeout=10,
        )
        return r.status_code in (200, 204)
    except Exception as e:
        print(f"[Discord] {e}")
        return False


def send_telegram(signal) -> bool:
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHANNEL_ID:
        return False
    msg = format_telegram(signal)
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
            json={"chat_id": TELEGRAM_CHANNEL_ID, "text": msg,
                  "parse_mode": "HTML", "disable_web_page_preview": True},
            timeout=10,
        )
        return r.json().get("ok", False)
    except Exception as e:
        print(f"[Telegram] {e}")
        return False


def send_alert(signal) -> dict:
    d = asdict(signal) if hasattr(signal, "__dataclass_fields__") else signal
    print(f"[Alert] {d['symbol']} | {d.get('expansion',{}).get('direction','?').upper()} bias | Score: {d['confidence']:.0f} ({d['tag']})")
    return {
        "discord":  send_discord(signal),
        "telegram": send_telegram(signal),
    }
