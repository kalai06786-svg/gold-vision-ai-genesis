"""GOLD VISION — Live High-Impact USD News Calendar & Shield."""
import requests
import pandas as pd

FF_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
INV_KW = ("unemployment", "jobless", "claims")

def _bias_hint(title: str, forecast: str) -> str:
    t = title.lower()
    f = forecast.strip() if forecast else "Forecast"
    if any(k in t for k in INV_KW):
        return f"Actual > {f} -> Gold BULLISH | < {f} -> BEARISH"
    return f"Actual > {f} -> Gold BEARISH | < {f} -> BULLISH"

def fetch_usd_news(high_only: bool = True):
    try:
        r = requests.get(FF_URL, timeout=10,
                         headers={"User-Agent": "GoldVision/1.0"})
        r.raise_for_status()
        items = r.json()
    except Exception:
        return []
    now = pd.Timestamp.now(tz="UTC")
    out = []
    for ev in items:
        if str(ev.get("country", "")).upper() != "USD":
            continue
        imp = str(ev.get("impact", "")).strip()
        if high_only and imp != "High":
            continue
        dt_raw = ev.get("date")
        if not dt_raw:
            continue
        try:
            ts = pd.to_datetime(dt_raw, utc=True)
        except Exception:
            continue
        ist = ts.tz_convert("Asia/Kolkata").strftime(
            "%a %d %b, %I:%M %p IST")
        mins = int((ts - now).total_seconds() // 60)
        fc = str(ev.get("forecast") or "—").strip() or "—"
        pv = str(ev.get("previous") or "—").strip() or "—"
        title = str(ev.get("title", "USD Event")).strip()
        out.append({
            "title": title, "impact": imp, "time_utc": ts.isoformat(),
            "time_ist": ist, "forecast": fc, "previous": pv,
            "mins_until": mins, "bias_hint": _bias_hint(title, fc),
        })
    out.sort(key=lambda x: x["time_utc"])
    return out

def active_news_shield(events, window_min: int = 15):
    for ev in events:
        if ev.get("impact") == "High" and abs(ev["mins_until"]) <= window_min:
            return ev
    return None
