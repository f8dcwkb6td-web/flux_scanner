"""
Storage Layer — SQLite
=======================
No Google account needed. Signals stored in a local SQLite database.
Database file: signals.db (created automatically in same folder as script)
"""

import sqlite3
import os
from dataclasses import asdict
from typing import Optional

# ─── CONFIG ───────────────────────────────────────────────────────────────────

DB_PATH = os.getenv("DB_PATH", "signals.db")

CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS signals (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp       TEXT,
    symbol          TEXT,
    signal          TEXT,
    entry           REAL,
    stop_loss       REAL,
    take_profit     REAL,
    confidence      REAL,
    tag             TEXT,

    -- Compression
    comp_duration   INTEGER,
    comp_strength   REAL,
    comp_atr_pct    REAL,
    comp_range_high REAL,
    comp_range_low  REAL,

    -- Expansion
    exp_direction   TEXT,
    exp_momentum    REAL,
    exp_vol_ratio   REAL,
    exp_vol_confirmed INTEGER,

    -- Trap
    trap_detected   INTEGER,
    trap_type       TEXT,
    trap_severity   REAL,

    -- Microstructure
    ofi_score       REAL,
    ofi_bullish     INTEGER,
    sweep_detected  INTEGER,
    sweep_direction TEXT,
    vol_regime      TEXT,
    session         TEXT
)
"""


# ─── INIT ─────────────────────────────────────────────────────────────────────

def _get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute(CREATE_TABLE)
    conn.commit()
    return conn


# ─── PUBLIC API ───────────────────────────────────────────────────────────────

def store_signal(signal) -> bool:
    """
    Inserts a FinalSignal into the SQLite database.
    Returns True on success.
    """
    d     = asdict(signal) if hasattr(signal, "__dataclass_fields__") else signal
    comp  = d.get("compression", {})
    exp   = d.get("expansion", {})
    trap  = d.get("trap", {})
    micro = d.get("microstructure", {})

    row = (
        d.get("timestamp"),
        d.get("symbol"),
        d.get("signal"),
        d.get("entry"),
        d.get("stop_loss"),
        d.get("take_profit"),
        d.get("confidence"),
        d.get("tag"),
        # Compression
        comp.get("duration"),
        comp.get("strength"),
        comp.get("atr_percentile"),
        comp.get("range_high"),
        comp.get("range_low"),
        # Expansion
        exp.get("direction"),
        exp.get("momentum_score"),
        exp.get("vol_ratio"),
        int(exp.get("volume_confirmed", False)),
        # Trap
        int(trap.get("detected", False)),
        trap.get("trap_type"),
        trap.get("severity"),
        # Microstructure
        micro.get("ofi_score"),
        int(micro.get("ofi_bullish", False)),
        int(micro.get("sweep_detected", False)),
        micro.get("sweep_direction"),
        micro.get("vol_regime"),
        micro.get("session"),
    )

    sql = """
        INSERT INTO signals (
            timestamp, symbol, signal, entry, stop_loss, take_profit, confidence, tag,
            comp_duration, comp_strength, comp_atr_pct, comp_range_high, comp_range_low,
            exp_direction, exp_momentum, exp_vol_ratio, exp_vol_confirmed,
            trap_detected, trap_type, trap_severity,
            ofi_score, ofi_bullish, sweep_detected, sweep_direction, vol_regime, session
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """

    try:
        conn = _get_conn()
        conn.execute(sql, row)
        conn.commit()
        conn.close()
        print(f"[Storage] Saved: {d['symbol']} {d['signal']} @ {d['entry']} ({d['confidence']:.1f}%)")
        return True
    except Exception as e:
        print(f"[Storage] Error: {e}")
        return False


def get_recent_signals(n: int = 200) -> list[dict]:
    """Returns last N signals as list of dicts, newest first."""
    try:
        conn  = _get_conn()
        rows  = conn.execute(
            "SELECT * FROM signals ORDER BY id DESC LIMIT ?", (n,)
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]
    except Exception as e:
        print(f"[Storage] Read error: {e}")
        return []


def get_stats() -> dict:
    """Returns basic stats for dashboard metrics."""
    try:
        conn = _get_conn()
        total     = conn.execute("SELECT COUNT(*) FROM signals").fetchone()[0]
        avg_conf  = conn.execute("SELECT AVG(confidence) FROM signals").fetchone()[0] or 0
        extreme   = conn.execute("SELECT COUNT(*) FROM signals WHERE tag='EXTREME'").fetchone()[0]
        bull      = conn.execute("SELECT COUNT(*) FROM signals WHERE exp_direction='bullish'").fetchone()[0]
        bear      = conn.execute("SELECT COUNT(*) FROM signals WHERE exp_direction='bearish'").fetchone()[0]
        conn.close()
        return {
            "total":    total,
            "avg_conf": round(avg_conf, 1),
            "extreme":  extreme,
            "bull":     bull,
            "bear":     bear,
        }
    except Exception as e:
        print(f"[Storage] Stats error: {e}")
        return {"total": 0, "avg_conf": 0, "extreme": 0, "bull": 0, "bear": 0}
