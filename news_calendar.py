"""GOLD VISION — Live High-Impact USD News Calendar & Shield."""
import requests
import pandas as pd

FF_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
INV_KW = ("unemployment", "jobless", "claims")

def _bias_hint(title: str, forecast: str) -> str:
    t = title.lower()
    f = forecast.strip() if forecast else "Forecast"
    if any(k in t for k in INV_KW):
        return f"Above {f} = Gold UP | Below {f} = Gold DOWN"
    return f"Above {f} = Gold DOWN | Below {f} = Gold UP"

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


def fetch_macro_clues():
    try:
        import yfinance as yf
        def _chg(sym):
            d = yf.download(sym, period="10d", interval="1d",
                            progress=False, auto_adjust=False)
            if isinstance(d.columns, pd.MultiIndex):
                d.columns = d.columns.get_level_values(0)
            c = d["Close"].dropna()
            if len(c) < 2: return None, None
            cur = float(c.iloc[-1])
            prv = float(c.iloc[-5 if len(c) >= 5 else 0])
            pct = ((cur - prv) / prv) * 100.0 if prv else 0.0
            return cur, pct
        dxy, dp = _chg("DX-Y.NYB")
        y10, yp = _chg("^TNX")
        if dxy is None or y10 is None: return None
        if dp < -0.15 and yp < -0.5:
            lean = "GOLD UP (Dollar & Yields Falling)"
        elif dp > 0.15 and yp > 0.5:
            lean = "GOLD DOWN (Dollar & Yields Rising)"
        else:
            lean = "MIXED (Wait for Actual News)"
        return {
            "dxy": (f"{dxy:.2f} ({dp:+.2f}%) · "
                    + ('<span style="color:#F1525B;">STRONG</span>'
                       if dp > 0.15 else
                       ('<span style="color:#00B578;">WEAK</span>'
                        if dp < -0.15 else 'NEUTRAL'))),
            "us10y": f"{y10:.2f}% ({yp:+.2f}% 5d)",
            "lean": lean,
        }
    except Exception:
        return None
