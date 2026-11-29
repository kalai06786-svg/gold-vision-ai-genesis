"""GOLD VISION AI GENESIS — Live XAUUSD Trade W Terminal."""
import os, sys, requests
from pathlib import Path
import pandas as pd, streamlit as st

ROOT = Path(__file__).resolve().parent
for p in (str(ROOT), str(ROOT / "smc_ict")):
    if p not in sys.path: sys.path.insert(0, p)

from data.providers.oanda import OANDAConnector
from data.normalisation.normalizer import CandleNormalizer
from data.validation.quality_validator import CandleQualityValidator
from indicators.engine import TechnicalIndicatorEngine
from ict.ict_engine import ICTEngine
from signal_engine.signal_generator import GoldVisionSignalEngine
from ui_components import (
    inject_tw_theme, render_tw_header, render_tw_chart,
    render_tw_action_bar, render_rows_card, fmt_mtf)

LOGO = ROOT / "logo.png"
st.set_page_config(
    page_title="GOLD VISION",
    page_icon=str(LOGO) if LOGO.is_file() else None,
    layout="centered")

def _sec(k):
    try: return str(st.secrets.get(k, "")).strip()
    except Exception: return ""

oa_tok, td_key = _sec("OANDA_API_TOKEN"), _sec("TWELVE_DATA_API_KEY")
c1, c2, c3 = st.columns([1, 5, 2])
if LOGO.is_file(): c1.image(str(LOGO), width=40)
feeds = ["OANDA Practice (XAUUSD)", "Twelve Data Live (XAU/USD)"]
src = c2.selectbox("Feed", feeds,
                   index=1 if (td_key and not oa_tok) else 0,
                   label_visibility="collapsed")
dark = c3.toggle("Dark", value=False)
inject_tw_theme(dark_mode=dark)

@st.cache_data(ttl=60)
def load_xau(name):
    norm = CandleNormalizer()
    if name.startswith("OANDA"):
        if not oa_tok:
            raise RuntimeError(
                "Add OANDA_API_TOKEN in Manage app -> Secrets")
        os.environ["OANDA_API_TOKEN"] = oa_tok
        oa = OANDAConnector("practice")
        return (oa.fetch_candles("M5", 500),
                oa.fetch_candles("M15", 200),
                oa.fetch_candles("H1", 150))
    if not td_key:
        raise RuntimeError(
            "Add TWELVE_DATA_API_KEY in Manage app -> Secrets")
    def _td(iv, sz):
        r = requests.get("https://api.twelvedata.com/time_series",
                         params={"symbol": "XAU/USD", "interval": iv,
                                 "outputsize": sz, "apikey": td_key,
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
        df = df[~wk].reset_index(drop=True)
        return df[["timestamp", "Open", "High", "Low", "Close", "Volume"]]
    raw5 = _td("5min", 2500)
    def _rs(d, rl):
        return (d.set_index("timestamp").resample(rl).agg(
            {"Open": "first", "High": "max", "Low": "min",
             "Close": "last", "Volume": "sum"})
            .dropna().reset_index())
    m5, _ = norm.normalize(raw5, "TWELVEDATA", "M5")
    m15, _ = norm.normalize(_rs(raw5, "15min"), "TWELVEDATA", "M15")
    h1, _ = norm.normalize(_rs(raw5, "1h"), "TWELVEDATA", "H1")
    return (m5.tail(500).reset_index(drop=True),
            m15.tail(200).reset_index(drop=True),
            h1.tail(150).reset_index(drop=True))

if st.button("Refresh Live XAUUSD", type="primary",
             use_container_width=True):
    st.cache_data.clear()

try:
    m5, m15, h1 = load_xau(src)
except Exception as exc:
    st.error(f"{src}: {exc}")
    st.stop()

now_utc = pd.Timestamp.now(tz="UTC")
age_m = max(0, int((now_utc - m5["timestamp"].max()
                    ).total_seconds() // 60))
eng = GoldVisionSignalEngine(min_candles=30)
eng.qv = CandleQualityValidator(min_candles=30, max_intraday_gaps=15)
card = eng.generate(m5, m15, h1, instrument="XAUUSD",
                    reference_time=now_utc)
rk = card.get("risk") or {}
sc = card.get("scores") or {}
bull, bear = sc.get("bull", 0.0), sc.get("bear", 0.0)
cl = float(m5["Close"].iloc[-1])
o0 = float(m5["Open"].iloc[0])
pct = ((cl - o0) / o0) * 100.0 if o0 else 0.0
tag = (f"LIVE · {age_m}m ago" if age_m <= 15
       else f"CLOSED/STALE · {age_m // 60}h {age_m % 60}m ago")
render_tw_header("XAUUSD", cl, pct,
                 card.get("direction", "WAIT"), feed=tag)

t1, t2, t3, t4 = st.tabs(["Chart", "Signal", "Indicators", "Backtest"])
with t1:
    tf = st.radio("TF", ["Line", "5m", "15m", "1H"], index=1,
                  horizontal=True, label_visibility="collapsed")
    if tf == "Line":
        render_tw_chart(m5, rk, mode="Line", dark=dark)
    else:
        df_t = m5 if tf == "5m" else (m15 if tf == "15m" else h1)
        render_tw_chart(df_t, rk, mode="Candles", dark=dark)
    render_tw_action_bar(cl, bull, bear)
    v = rk.get("volatility_context") or {}
    rp = (f"{rk.get('entry_reference') or '—'} / "
          f"{rk.get('stop_loss_reference') or '—'} / "
          f"{rk.get('take_profit_reference') or '—'}")
    render_rows_card([
        ("MTF (H1/M15/M5)", fmt_mtf(card.get("mtf_biases") or {})),
        ("Confluence (B/S)", f"{bull} / {bear}"),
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
        ("Reason", card.get("reason", "—")),
        ("Risk / Reward", rr),
        ("Invalidation", rk.get("invalidation_condition", "—")),
        ("Supporting", se), ("Conflicting", ce)])
    st.caption(
        f"UTC: {card.get('timestamp_utc', '—')} | Analysis Only")
with t3:
    ind = TechnicalIndicatorEngine().analyze(m5)
    ict = ICTEngine().analyze(m5)
    rows = [(k, str(val)) for k, val in ind["latest"].items()]
    rows += [("ICT Zone", f"{ict['zone']} ({ict['session']})"),
             ("Regime", card.get("market_regime", "—"))]
    render_rows_card(rows)
with t4:
    st.caption("Chronological M5 backtest (SL-first).")
    render_rows_card([
        ("M5 Bars", str(len(m5))),
        ("M15 / H1 Bars", f"{len(m15)} / {len(h1)}")])
