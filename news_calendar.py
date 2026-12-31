"""GOLD VISION — Live High-Impact USD News Calendar & Shield."""
import json
from pathlib import Path
import requests
import pandas as pd

TV_URL = "https://economic-calendar.tradingview.com/events"
FF_URLS = (
    "https://nfs.faireconomy.media/ff_calendar_thisweek.json",
    "https://cdn-nfs.faireconomy.media/ff_calendar_thisweek.json",
)
INV_KW = ("unemployment", "jobless", "claims")
CACHE_DIR = Path(__file__).resolve().parent / "signals_data"
CACHE_FILE = CACHE_DIR / "news_cache.json"
CACHE_TTL_SEC, MAX_STALE_SEC = 120, 7 * 86400
_LAST_STATUS = {"source": None, "fetched_utc": None, "count": 0, "error": None, "from_cache": False}

def get_news_status() -> dict:
    return dict(_LAST_STATUS)

def _bias_hint(title: str, forecast: str) -> str:
    f = forecast.strip() if forecast else "Forecast"
    if any(k in title.lower() for k in INV_KW):
        return f"Above {f} = Gold UP | Below {f} = Gold DOWN"
    return f"Above {f} = Gold DOWN | Below {f} = Gold UP"

def _fmt_val(val, unit="") -> str:
    if val is None or str(val).strip() == "": return "—"
    s, u = str(val).strip(), str(unit or "").strip()
    return f"{s}{u}" if (u and not s.endswith(u)) else s

def _refresh_mins(events, now=None):
    cur = pd.Timestamp.now(tz="UTC") if now is None else pd.Timestamp(now)
    if cur.tzinfo is None: cur = cur.tz_localize("UTC")
    out = []
    for ev in events:
        it = dict(ev)
        try:
            ts = pd.to_datetime(it["time_utc"], utc=True)
            it["mins_until"] = int((ts - cur).total_seconds() // 60)
        except Exception:
            pass
        out.append(it)
    out.sort(key=lambda x: x.get("time_utc", ""))
    return out

def _load_cache(high_only: bool):
    if not CACHE_FILE.is_file(): return None
    try:
        d = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        if not isinstance(d, dict) or not isinstance(d.get("events"), list): return None
        if bool(d.get("high_only", True)) != bool(high_only): return None
        age = (pd.Timestamp.now(tz="UTC") - pd.to_datetime(d.get("fetched_utc"), utc=True)).total_seconds()
        return (d, age) if 0 <= age <= MAX_STALE_SEC else None
    except Exception:
        return None

def _save_cache(events, source: str, high_only: bool, fetched_utc: str):
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        CACHE_FILE.write_text(json.dumps({"source": source, "fetched_utc": fetched_utc,
            "high_only": bool(high_only), "events": events}, indent=2), encoding="utf-8")
    except Exception:
        pass

def _fetch_tv(high_only: bool, now):
    hdr = {"User-Agent": "Mozilla/5.0", "Origin": "https://www.tradingview.com",
           "Referer": "https://www.tradingview.com/", "Accept": "application/json"}
    params = {"from": (now - pd.Timedelta(days=1)).strftime("%Y-%m-%dT00:00:00.000Z"),
              "to": (now + pd.Timedelta(days=7)).strftime("%Y-%m-%dT23:59:59.000Z"), "countries": "US"}
    r = requests.get(TV_URL, params=params, headers=hdr, timeout=12); r.raise_for_status()
    items = r.json().get("result")
    if not isinstance(items, list): raise ValueError("Bad TradingView payload")
    imap, out = {1: "High", 0: "Medium", -1: "Low"}, []
    for ev in items:
        if str(ev.get("country", "")).upper() != "US" and str(ev.get("currency", "")).upper() != "USD": continue
        imp = imap.get(ev.get("importance"), "Low")
        if high_only and imp != "High": continue
        if not ev.get("date"): continue
        try: ts = pd.to_datetime(ev["date"], utc=True)
        except Exception: continue
        u = ev.get("unit") or ""
        fc, pv = _fmt_val(ev.get("forecast"), u), _fmt_val(ev.get("previous"), u)
        ac = _fmt_val(ev.get("actual"), u)
        t = str(ev.get("title", "USD Event")).strip()
        out.append({"title": t, "impact": imp, "time_utc": ts.isoformat(),
                    "time_ist": ts.tz_convert("Asia/Kolkata").strftime("%a %d %b, %I:%M %p IST"),
                    "actual": ac, "forecast": fc, "previous": pv, "mins_until": int((ts - now).total_seconds() // 60),
                    "bias_hint": _bias_hint(t, fc)})
    return _refresh_mins(out, now)

def _fetch_ff(high_only: bool, now):
    hdr, err = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}, None
    for url in FF_URLS:
        try:
            r = requests.get(url, headers=hdr, timeout=12); r.raise_for_status()
            items = r.json()
            if not isinstance(items, list): raise ValueError("Non-list FF response")
            out = []
            for ev in items:
                if str(ev.get("country", "")).upper() != "USD": continue
                imp = str(ev.get("impact", "")).strip()
                if high_only and imp != "High": continue
                if not ev.get("date"): continue
                try: ts = pd.to_datetime(ev["date"], utc=True)
                except Exception: continue
                fc = str(ev.get("forecast") or "—").strip() or "—"
                pv = str(ev.get("previous") or "—").strip() or "—"
                ac = str(ev.get("actual") or "—").strip()
                t = str(ev.get("title", "USD Event")).strip()
                out.append({"title": t, "impact": imp, "time_utc": ts.isoformat(),
                            "time_ist": ts.tz_convert("Asia/Kolkata").strftime("%a %d %b, %I:%M %p IST"),
                            "actual": ac, "forecast": fc, "previous": pv, "mins_until": int((ts - now).total_seconds() // 60),
                            "bias_hint": _bias_hint(t, fc)})
            return _refresh_mins(out, now)
        except Exception as exc:
            err = exc
    raise RuntimeError(f"Forex Factory failed: {err}")

def fetch_usd_news(high_only: bool = True, force_refresh: bool = False):
    now = pd.Timestamp.now(tz="UTC")
    cached = _load_cache(high_only)
    if not force_refresh and cached and cached[1] <= CACHE_TTL_SEC and cached[0]["events"]:
        d, age = cached
        evs = _refresh_mins(d["events"], now)
        _LAST_STATUS.update({"source": f"{d.get('source', 'Disk')} (Cache {int(age // 60)}m)",
                             "fetched_utc": d.get("fetched_utc"), "count": len(evs), "error": None, "from_cache": True})
        return evs
    errs, empty_src = [], None
    for name, fn in (("TradingView", _fetch_tv), ("Forex Factory", _fetch_ff)):
        try:
            evs = fn(high_only, now)
            if evs:
                iso = now.isoformat()
                _save_cache(evs, name, high_only, iso)
                _LAST_STATUS.update({"source": name, "fetched_utc": iso, "count": len(evs), "error": None, "from_cache": False})
                return evs
            empty_src = empty_src or name
        except Exception as exc:
            errs.append(f"{name}: {exc}")
    if cached and cached[0]["events"]:
        d, age = cached
        evs = _refresh_mins(d["events"], now)
        _LAST_STATUS.update({"source": f"{d.get('source', 'Disk')} (Stale Cache {int(age // 60)}m)",
                             "fetched_utc": d.get("fetched_utc"), "count": len(evs),
                             "error": " | ".join(errs) or None, "from_cache": True})
        return evs
    _LAST_STATUS.update({"source": empty_src or "Unavailable", "fetched_utc": now.isoformat(),
                         "count": 0, "error": " | ".join(errs) or None, "from_cache": False})
    return []

def active_news_shield(events, window_min: int = 15, now_utc=None):
    now = pd.Timestamp.now(tz="UTC") if now_utc is None else pd.Timestamp(now_utc)
    if now.tzinfo is None: now = now.tz_localize("UTC")
    for ev in events or []:
        if ev.get("impact") != "High": continue
        mins = ev.get("mins_until")
        if ev.get("time_utc"):
            try:
                mins = int((pd.to_datetime(ev["time_utc"], utc=True) - now).total_seconds() // 60)
                ev["mins_until"] = mins
            except Exception:
                pass
        if mins is not None and abs(mins) <= window_min:
            return ev
    return None

def fetch_macro_clues():
    try:
        import yfinance as yf
        def _chg(sym):
            d = yf.download(sym, period="10d", interval="1d", progress=False, auto_adjust=False)
            if isinstance(d.columns, pd.MultiIndex): d.columns = d.columns.get_level_values(0)
            c = d["Close"].dropna()
            if len(c) < 2: return None, None
            cur, prv = float(c.iloc[-1]), float(c.iloc[-5 if len(c) >= 5 else 0])
            return cur, (((cur - prv) / prv) * 100.0 if prv else 0.0)
        dxy, dp = _chg("DX-Y.NYB")
        y10, yp = _chg("^TNX")
        if dxy is None or y10 is None: return None
        lean = ("GOLD UP (Dollar & Yields Falling)" if (dp < -0.15 and yp < -0.5)
                else ("GOLD DOWN (Dollar & Yields Rising)" if (dp > 0.15 and yp > 0.5)
                      else "MIXED (Wait for Actual News)"))
        tag = ('<span style="color:#F1525B;">STRONG</span>' if dp > 0.15
               else ('<span style="color:#00B578;">WEAK</span>' if dp < -0.15 else 'NEUTRAL'))
        return {"dxy": f"{dxy:.2f} ({dp:+.2f}%) · {tag}", "us10y": f"{y10:.2f}% ({yp:+.2f}% 5d)", "lean": lean}
    except Exception:
        return None
