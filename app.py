"""GOLD VISION AI GENESIS — Live XAUUSD Trade W Terminal."""
import sys, requests
from pathlib import Path
import pandas as pd, streamlit as st

ROOT = Path(__file__).resolve().parent
for p in (str(ROOT), str(ROOT / "smc_ict")):
    if p not in sys.path: sys.path.insert(0, p)

from data.normalisation.normalizer import CandleNormalizer
from data.validation.quality_validator import CandleQualityValidator
from indicators.engine import TechnicalIndicatorEngine
from ict.ict_engine import ICTEngine
from signal_engine.signal_generator import GoldVisionSignalEngine
from volume_analyzer import attach_futures_volume
from news_predictor import render_news_predictor
from news_calendar import (
    fetch_usd_news, active_news_shield, fetch_macro_clues, get_news_status)
from ui_components import (
    inject_tw_theme, render_tw_header, render_tw_chart,
    render_tw_action_bar, render_rows_card, fmt_mtf)
from signal_tracker import (record_signal, update_signals, summarize_signals, render_signals_tab)

LOGO = ROOT / "logo.png"
st.set_page_config(
    page_title="GOLD VISION",
    page_icon=str(LOGO) if LOGO.is_file() else None,
    layout="centered")

def _sec(k):
    try: return str(st.secrets.get(k, "")).strip()
    except Exception: return ""

td_key = _sec("TWELVE_DATA_API_KEY")
c1, c2, c3 = st.columns([1, 3, 2])
if LOGO.is_file(): c1.image(str(LOGO), width=38)
auto_ref = c2.toggle("Auto 30s", value=False)
dark = c3.toggle("Dark", value=False)
inject_tw_theme(dark_mode=dark)

def load_news(): return fetch_usd_news(True)
@st.cache_data(ttl=900)
def load_macro(): return fetch_macro_clues()

@st.cache_data(ttl=30)
def load_xau(key):
    if not key:
        raise RuntimeError(
            "Add TWELVE_DATA_API_KEY in Manage app -> Secrets")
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

if st.button("Refresh Live XAUUSD", type="primary",
             use_container_width=True):
    load_xau.clear()

def render_terminal():
    try:
        m5, m15, h1 = load_xau(td_key)
    except Exception as exc:
        st.error(f"XAU/USD Feed: {exc}")
        return
    now_utc = pd.Timestamp.now(tz="UTC")
    age_m = max(0, int((now_utc - m5["timestamp"].max()
                        ).total_seconds() // 60))
    eng = GoldVisionSignalEngine(min_candles=30)
    eng.qv = CandleQualityValidator(min_candles=30,
                                    max_intraday_gaps=15)
    news_ev = load_news()
    shield = active_news_shield(news_ev, 15)
    card = eng.generate(m5, m15, h1, instrument="XAUUSD",
                        reference_time=now_utc)
    if shield and card.get("direction") in ("BUY", "SELL"):
        t_sh = shield.get("title", "USD News")
        card["direction"] = "WAIT"
        card["reason"] = f"NEWS_SHIELD:{t_sh}"
        card["risk"] = eng.risk.evaluate("WAIT", None, None)
    record_signal(card, now_utc)
    px_now = float(m5["Close"].iloc[-1])
    sig_i = update_signals(m5, px_now, now_utc)
    sig_s = summarize_signals(sig_i)
    rk = card.get("risk") or {}
    sc = card.get("scores") or {}
    bull, bear = sc.get("bull", 0.0), sc.get("bear", 0.0)
    cl = float(m5["Close"].iloc[-1])
    o0 = float(m5["Open"].iloc[0])
    pct = ((cl - o0) / o0) * 100.0 if o0 else 0.0
    tag = (f"LIVE · {age_m}m ago" if age_m <= 15
           else f"CLOSED/STALE · {age_m // 60}h {age_m % 60}m ago")
    if shield:
        st.warning(f"USD NEWS SHIELD: {shield['title']} ({shield['time_ist']}) — Signals paused ±15m")
    render_tw_header("XAUUSD", cl, pct,
                     card.get("direction", "WAIT"), feed=tag)

    t1, t2, tn, t3, t4, t5 = st.tabs(
        ["Chart", "Signal", "News", "Indicators", "Backtest", "Signals"])
    with t1:
        tf = st.radio("TF", ["Line", "5m", "15m", "1H"], index=1,
                      horizontal=True, label_visibility="collapsed")
        tf_s = (300 if tf in ("Line", "5m")
                else (900 if tf == "15m" else 3600))
        if tf == "Line":
            render_tw_chart(m5, rk, mode="Line", dark=dark,
                            ws_key=td_key, tf_sec=300, sr=card.get("sr"), vp=card.get("vol_profile"))
        else:
            df_t = m5 if tf == "5m" else (m15 if tf == "15m" else h1)
            render_tw_chart(df_t, rk, mode="Candles", dark=dark,
                            ws_key=td_key, tf_sec=tf_s, sr=card.get("sr"), vp=card.get("vol_profile"))
        render_tw_action_bar(cl, bull, bear)
        v = rk.get("volatility_context") or {}
        rp = (f"{rk.get('entry_reference') or '—'} / "
              f"{rk.get('stop_loss_reference') or '—'} / "
              f"{rk.get('take_profit_reference') or '—'}")
        render_rows_card([
            ("MTF (H1/M15/M5)", fmt_mtf(card.get("mtf_biases") or {})),
            ("Confluence (B/S)", f"{bull} / {bear}"),
            ("Market Volume", (card.get("volume") or {}).get("summary", "—")),
            ("Volume Profile", (card.get("vol_profile") or {}).get("summary", "—")),
            ("ATR-14",
             f"{v.get('atr_14', '—')} ({v.get('regime', '—')})"),
            ("Entry / SL / TP", rp)])
    with t2:
        rr = (f"1:{rk['risk_reward_ratio']}"
              if rk.get("risk_reward_ratio") else "—")
        se = ", ".join(card.get("supporting_evidence") or []) or "—"
        ce = ", ".join(card.get("conflicting_evidence") or []) or "—"
        dec = (f"{card.get('direction', 'WAIT')} "
               f"({card.get('signal_state', 'STALE')})")
        render_rows_card([
            ("Decision", dec),
            ("Chart Patterns", (card.get("patterns") or {}).get("summary", "None detected")),
            ("Market Volume", (card.get("volume") or {}).get("summary", "—")),
            ("Volume Profile", (card.get("vol_profile") or {}).get("summary", "—")),
            ("Support / Resistance", (card.get("sr") or {}).get("summary", "—")),
            ("Reason", card.get("reason", "—")),
            ("Risk / Reward", rr),
            ("TP1 / TP2", rk.get("tp_summary", "—")),
            ("Invalidation", rk.get("invalidation_condition", "—")),
            ("Supporting", se), ("Conflicting", ce)])
        st.caption(
            f"UTC: {card.get('timestamp_utc', '—')} | Analysis Only")
    with tn:
        mc = load_macro()
        if mc:
            st.caption("Pre-News Macro Clues (5-Day US Trend)")
            render_rows_card([
                ("US Dollar (DXY)", mc["dxy"]),
                ("US 10Y Yield", mc["us10y"]),
                ("Macro Lean", mc["lean"])])
        h1_b = (card.get("mtf_biases") or {}).get("H1")
        render_news_predictor(st, render_rows_card,
            news_ev, m5, h1_b, mc)
        st.caption("High-impact USD events this week (IST)")
        _ns = get_news_status()
        if _ns.get("source"):
            st.caption(f"Feed: {_ns['source']} ({_ns.get('count', len(news_ev))} events)")
        if not news_ev:
            st.info(f"No High-Impact USD events loaded ({_ns.get('error') or 'none scheduled'}).")
        for ev in news_ev:
            render_rows_card([
                ("Event", ev["title"]),
                ("Time", ev["time_ist"]),
                ("Forecast / Previous",
                 f"{ev['forecast']} / {ev['previous']}"),
                ("Gold Bias", ev["bias_hint"])])
    with t3:
        ind = TechnicalIndicatorEngine().analyze(m5)
        ict = ICTEngine().analyze(m5)
        vd = card.get("volume") or {}
        rows = []
        for k, val in ind["latest"].items():
            if k == "VWAP" and val is None and vd.get("vwap"):
                vp = vd.get("vwap_pos", "")
                val = f"{vd['vwap']} ({vp})"
            elif k == "VOL_RATIO_20" and val is None:
                val = f"{vd.get('ratio', 1.0):.2f}x"
            rows.append((k, str(val)))
        vd = card.get("volume") or {}
        bp = vd.get("buy_pct", 50)
        sp = vd.get("sell_pct", 50)
        rows += [("Buy / Sell Vol", f"{bp}% / {sp}%"),
            ("Volume Feed", vd.get("source", "—"))]
        rows += [("ICT Zone", f"{ict['zone']} ({ict['session']})"),
                 ("Regime", card.get("market_regime", "—"))]
        render_rows_card(rows)
    with t4:
        st.caption("Chronological M5 backtest (SL-first).")
        render_rows_card([
            ("M5 Bars", str(len(m5))),
            ("M15 / H1 Bars", f"{len(m15)} / {len(h1)}")])

    with t5:
        render_signals_tab(st, render_rows_card, sig_s)

if auto_ref and hasattr(st, "fragment"):
    st.fragment(run_every=30)(render_terminal)()
else:
    render_terminal()
