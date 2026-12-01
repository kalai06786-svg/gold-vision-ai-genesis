"""GOLD VISION — Signal Folder & IST Live/History Tracker."""
import json
from pathlib import Path
from zoneinfo import ZoneInfo
import pandas as pd

IST = ZoneInfo("Asia/Kolkata")
DIR = Path(__file__).resolve().parent / "signals_data"
LOG = DIR / "signals_log.json"

def _ist(ts):
    if not ts: return "—"
    t = pd.Timestamp(ts)
    if t.tzinfo is None: t = t.tz_localize("UTC")
    return t.tz_convert(IST).strftime("%d %b, %I:%M %p IST")

def _dur(ts, now_utc):
    t = pd.Timestamp(ts)
    if t.tzinfo is None: t = t.tz_localize("UTC")
    m = max(0, int((now_utc - t).total_seconds() // 60))
    return f"{m}m" if m < 60 else f"{m // 60}h {m % 60}m"

def load_signals():
    DIR.mkdir(parents=True, exist_ok=True)
    if not LOG.is_file(): return []
    try:
        d = json.loads(LOG.read_text(encoding="utf-8"))
        return d if isinstance(d, list) else []
    except Exception: return []

def save_signals(items):
    DIR.mkdir(parents=True, exist_ok=True)
    LOG.write_text(json.dumps(items[-100:], indent=2))

def clear_signals(): save_signals([])

def record_signal(card):
    d = card.get("direction", "WAIT")
    rk = card.get("risk") or {}
    ts = str(card.get("timestamp_utc") or "")
    if d not in ("BUY", "SELL") or not rk.get("risk_approved"):
        return load_signals()
    if not ts or not rk.get("entry_reference"):
        return load_signals()
    items = load_signals()
    sid = f"{ts}_{d}"
    if any(x.get("id") == sid for x in items): return items
    tp = rk.get("take_profit_reference")
    items.append({
        "id": sid, "direction": d, "status": "RUNNING",
        "start_utc": ts, "start_ist": _ist(ts),
        "entry": float(rk["entry_reference"]),
        "sl": float(rk["stop_loss_reference"]),
        "tp1": float(rk.get("tp1") or tp),
        "tp2": float(rk.get("tp2") or tp),
        "tp3": float(rk.get("tp3") or tp),
        "best_tp": 0, "exit_price": None,
        "exit_ist": "—", "pnl_pts": 0.0})
    save_signals(items)
    return items
