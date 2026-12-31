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

def close_manual(sid, mode):
    items = load_signals()
    now_u = pd.Timestamp.now(tz="UTC").isoformat()
    for it in items:
        if it.get("id") != sid or it.get("status") != "RUNNING":
            continue
        ex = float(it["sl"] if mode == "SL" else it["tp1"])
        st_t = "LOSS (SL)" if mode == "SL" else "WIN (TP1)"
        _close(it, st_t, ex, now_u,
               float(it["entry"]), it["direction"])
        save_signals(items); return

def _sync_gh_clear():
  import base64, requests, streamlit as st
  tok = str(st.secrets.get("GITHUB_PAT", "")).strip()
  if not tok: return
  u = ("https://api.github.com/repos/kalai06786-svg/"
       "gold-vision-ai-genesis/contents/"
       "signals_data/signals_log.json")
  hd = {"Authorization": f"token {tok}"}
  r = requests.get(u, headers=hd, timeout=10)
  if r.status_code != 200: return
  sha = r.json().get("sha")
  b64 = base64.b64encode(b"[]").decode()
  requests.put(u, headers=hd, timeout=10, json={
    "message": "Clear signal history", "content": b64,
    "sha": sha})

def clear_signals():
  save_signals([])
  try: _sync_gh_clear()
  except Exception: pass


def record_signal(card, now_utc=None):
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
    rt = now_utc.isoformat() if now_utc is not None else ts
    items.append({
        "id": sid, "direction": d, "status": "RUNNING",
        "candle_utc": ts, "start_utc": rt,
        "start_ist": _ist(rt),
        "entry": round(float(rk["entry_reference"]), 2),
        "sl": round(float(rk["stop_loss_reference"]), 2),
        "tp1": float(rk.get("tp1") or tp),
        "tp2": float(rk.get("tp2") or tp),
        "best_tp": 0, "exit_price": None,
        "exit_ist": "—", "pnl_pts": 0.0})
    save_signals(items)
    return items

def _close(it, st_txt, ex, rt, en, d):
    it["status"], it["exit_price"] = st_txt, round(ex, 2)
    it["exit_ist"] = _ist(rt)
    p = (ex - en) if d == "BUY" else (en - ex)
    it["pnl_pts"] = round(p, 2)

def update_signals(m5_df, cur_px, now_utc):
    items = load_signals()
    if not items or m5_df is None or m5_df.empty:
        return items
    chg, tsc = False, pd.to_datetime(m5_df["timestamp"], utc=True)
    for it in items:
        if it.get("status") != "RUNNING": continue
        t0 = pd.Timestamp(it.get("candle_utc") or it["start_utc"])
        if t0.tzinfo is None: t0 = t0.tz_localize("UTC")
        d, en, sl = it["direction"], float(it["entry"]), float(it["sl"])
        t1, t2 = float(it["tp1"]), float(it["tp2"])
        btp = int(it.get("best_tp", 0))
        for _, r in m5_df[tsc >= t0].iterrows():
            hi, lo, rt = float(r["High"]), float(r["Low"]), str(r["timestamp"])
            hit_sl = (lo <= sl) if d == "BUY" else (hi >= sl)
            hit_t2 = (hi >= t2) if d == "BUY" else (lo <= t2)
            hit_t1 = (hi >= t1) if d == "BUY" else (lo <= t1)
            if hit_sl:
                ex = t1 if btp >= 1 else sl
                st_t = "WIN (TP1)" if btp >= 1 else "LOSS (SL)"
                _close(it, st_t, ex, rt, en, d); chg = True; break
            if hit_t2:
                it["best_tp"] = 2
                _close(it, "WIN (TP2)", t2, rt, en, d); chg = True; break
            if hit_t1 and btp < 1: btp = 1; it["best_tp"] = 1; chg = True
        if it.get("status") == "RUNNING":
            lp = (cur_px - en) if d == "BUY" else (en - cur_px)
            it["live_pts"] = round(lp, 2)
            it["run_time"] = _dur(it["start_utc"], now_utc)
    if chg: save_signals(items)
    return items

def summarize_signals(items):
    cl = [x for x in items if x.get("status") != "RUNNING"]
    rn = [x for x in items if x.get("status") == "RUNNING"]
    wn = [x for x in cl if str(x.get("status")).startswith("WIN")]
    ls = [x for x in cl if str(x.get("status")).startswith("LOSS")]
    tc = len(cl)
    wr = round((len(wn) / tc) * 100.0, 1) if tc else 0.0
    lr = round((len(ls) / tc) * 100.0, 1) if tc else 0.0
    np_ = round(sum(float(x.get("pnl_pts", 0.0)) for x in cl), 2)
    return {"total": len(items), "running_cnt": len(rn),
        "closed_cnt": tc, "wins": len(wn), "losses": len(ls),
        "win_rate": wr, "loss_rate": lr, "net_pts": np_,
        "running": rn[::-1], "history": cl[::-1]}

def render_signals_tab(st, render_card, sig_s):
    st.caption("Signal Folder · IST Time")
    wr, lr = sig_s["win_rate"], sig_s["loss_rate"]
    w, l = sig_s["wins"], sig_s["losses"]
    rn = sig_s["running_cnt"]
    render_card([
        ("Total Given", str(sig_s["total"])),
        ("Win / Loss Rate", f"{wr}% / {lr}%"),
        ("Wins / Losses / Live", f"{w} / {l} / {rn}"),
        ("Net Profit / Loss", f"{sig_s['net_pts']:+.2f} pts")])
    st.caption("Live Running Signals (IST)")
    if not sig_s["running"]:
        st.info("No live running signals.")
    for r in sig_s["running"]:
        lp = r.get("live_pts", 0.0)
        lv = f"{r['sl']} / {r['tp1']} / {r['tp2']}"
        render_card([
            ("Signal", f"{r['direction']} · LIVE RUNNING"),
            ("Start Time", r["start_ist"]),
            ("Running Time", r.get("run_time", "0m")),
            ("Entry / Live P/L", f"{r['entry']} / {lp:+.2f} pts"),
            ("SL / TP1 / TP2", lv)])
        b1, b2 = st.columns(2)
        rid = r["id"]
        if b1.button("Close Loss (SL)", key=f"sl_{rid}"):
            close_manual(rid, "SL"); st.rerun()
        if b2.button("Close Win (TP1)", key=f"tp_{rid}"):
            close_manual(rid, "TP1"); st.rerun()
    st.caption("Given Signals History (IST)")
    if not sig_s["history"]:
        st.info("No closed signals yet.")
    for h in sig_s["history"][:20]:
        ex = f"{h['entry']} to {h['exit_price']}"
        render_card([
            ("Signal", f"{h['direction']} · {h['status']}"),
            ("Start (IST)", h["start_ist"]),
            ("Closed (IST)", h["exit_ist"]),
            ("Entry / Exit", ex),
            ("Profit / Loss", f"{h['pnl_pts']:+.2f} pts")])
    if st.button("Clear Signal Folder"):
        clear_signals(); st.rerun()
