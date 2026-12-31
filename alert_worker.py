"""GOLD VISION — 24/7 Background XAUUSD Telegram Alert Worker."""
import os, sys, requests
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent
for p in (str(ROOT), str(ROOT / "smc_ict")):
    if p not in sys.path: sys.path.insert(0, p)

from data.normalisation.normalizer import CandleNormalizer
from data.validation.quality_validator import CandleQualityValidator
from signal_engine.signal_generator import GoldVisionSignalEngine
from volume_analyzer import attach_futures_volume
from news_calendar import fetch_usd_news, active_news_shield
from signal_tracker import (load_signals, record_signal, update_signals)

def send_tg(msg: str):
    tok = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    cid = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not tok or not cid:
        raise RuntimeError("Missing TELEGRAM_BOT_TOKEN or CHAT_ID")
    u = f"https://api.telegram.org/bot{tok}/sendMessage"
    r = requests.post(u, json={"chat_id": cid, "text": msg},
                      timeout=15)
    r.raise_for_status()
    print("TELEGRAM_SENT")

def fetch_xau(key: str):
    norm = CandleNormalizer()
    r = requests.get("https://api.twelvedata.com/time_series",
                     params={"symbol": "XAU/USD", "interval": "5min",
                             "outputsize": 2500, "apikey": key,
                             "timezone": "UTC"}, timeout=15)
    r.raise_for_status()
    js = r.json()
    if "values" not in js:
        raise RuntimeError(js.get("message", "Twelve Data error"))
    df = pd.DataFrame(js["values"]).iloc[::-1].reset_index(drop=True)
    for col, k in (("Open", "open"), ("High", "high"),
                   ("Low", "low"), ("Close", "close")):
        df[col] = df[k].astype(float)
    df["Volume"] = 0.0
    df["timestamp"] = pd.to_datetime(df["datetime"], utc=True)
    wd, hr = df["timestamp"].dt.weekday, df["timestamp"].dt.hour
    wk = (wd == 5) | ((wd == 4) & (hr >= 22)) | ((wd == 6) & (hr < 22))
    raw5 = df[~wk][["timestamp", "Open", "High",
                    "Low", "Close", "Volume"]].reset_index(drop=True)
    raw5 = attach_futures_volume(raw5)
    def _rs(d, rl):
        return (d.set_index("timestamp").resample(rl).agg(
            {"Open": "first", "High": "max", "Low": "min",
             "Close": "last", "Volume": "sum"})
            .dropna().reset_index())
    now_u = pd.Timestamp.now(tz="UTC")
    def _mk(d, mins):
        d = d.copy()
        td = pd.Timedelta(minutes=mins)
        d["complete"] = (d["timestamp"] + td) <= now_u
        return d
    m5, _ = norm.normalize(_mk(raw5, 5), "TWELVEDATA", "M5")
    m15, _ = norm.normalize(
        _mk(_rs(raw5, "15min"), 15), "TWELVEDATA", "M15")
    h1, _ = norm.normalize(
        _mk(_rs(raw5, "1h"), 60), "TWELVEDATA", "H1")
    return (m5.tail(500).reset_index(drop=True),
            m15.tail(200).reset_index(drop=True),
            h1.tail(150).reset_index(drop=True))

def main():
    if "--test" in sys.argv:
        send_tg("GOLD VISION TEST ALERT: Telegram connected!\n"
                "Analysis Only — No Live Orders")
        return
    key = os.environ.get("TWELVE_DATA_API_KEY", "").strip()
    if not key:
        raise RuntimeError("Missing TWELVE_DATA_API_KEY")
    evs = fetch_usd_news(True)
    for ev in evs:
        if 11 <= ev["mins_until"] <= 15:
            send_tg(f"USD NEWS IN {ev['mins_until']}m: "
                    f"{ev['title']}\nTime: {ev['time_ist']}\n"
                    f"Forecast: {ev['forecast']} | Prev: {ev['previous']}\n"
                    f"{ev['bias_hint']}")
    sh = active_news_shield(evs, 15)
    if sh:
        print(f"NEWS_SHIELD_ACTIVE: {sh['title']}")
        return
    m5, m15, h1 = fetch_xau(key)
    now_utc = pd.Timestamp.now(tz="UTC")
    eng = GoldVisionSignalEngine(min_candles=30)
    eng.qv = CandleQualityValidator(min_candles=30,
                                    max_intraday_gaps=15)
    card = eng.generate(m5, m15, h1, instrument="XAUUSD",
                        reference_time=now_utc)
    d = card.get("direction", "WAIT")
    rk = card.get("risk") or {}
    print(f"EVAL: {d} | {card.get('reason')} | {card.get('timestamp_utc')}")
    prev = {x.get("id") for x in load_signals()}
    record_signal(card, now_utc)
    update_signals(m5, float(m5["Close"].iloc[-1]), now_utc)
    sid = f"{card.get('timestamp_utc')}_{d}"
    if (d in ("BUY", "SELL") and rk.get("risk_approved")
        and sid not in prev):
        sc = card.get("scores") or {}
        b = card.get("mtf_biases") or {}
        cl = float(m5["Close"].iloc[-1])
        msg = (
            f"GOLD VISION ALERT: {d} XAUUSD (M5)\n"
            f"Price: {cl:,.2f}\n"
            f"Entry: {rk.get('entry_reference')} | "
            f"SL: {rk.get('stop_loss_reference')} | "
            f"TP: {rk.get('take_profit_reference')}\n"
            f"TP1/TP2: {rk.get('tp_summary', '—')}\n"
            f"R:R 1:{rk.get('risk_reward_ratio')} | "
            f"Score B/S: {sc.get('bull')}/{sc.get('bear')}\n"
            f"MTF: {b.get('H1')}/{b.get('M15')}/{b.get('M5')}\n"
            f"Patterns: {(card.get('patterns') or {}).get('summary', 'None')}\n"
            f"S/R: {(card.get('sr') or {}).get('summary', '—')}\n"
            f"Volume: {(card.get('volume') or {}).get('summary', '—')}\n"
            f"Vol Profile: {(card.get('vol_profile') or {}).get('summary', '—')}\n"
            f"UTC: {card.get('timestamp_utc')}\n"
            f"Analysis Only — No Live Orders"
        )
        send_tg(msg)

if __name__ == "__main__":
    main()
