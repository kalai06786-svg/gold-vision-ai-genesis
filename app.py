"""GOLD VISION AI GENESIS — Live Trade W Mobile Terminal."""
import os, sys, requests
from pathlib import Path
import pandas as pd, streamlit as st, yfinance as yf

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

try:
    has_oa = bool(st.secrets.get("OANDA_API_TOKEN", ""))
except Exception:
    has_oa = False

c1, c2, c3 = st.columns([1, 5, 2])
if LOGO.is_file(): c1.image(str(LOGO), width=40)
feeds = ["Kraken Live Gold (PAXGUSD · No Key)",
         "OANDA Practice (XAUUSD)",
         "Yahoo GC=F (Futures Proxy)"]
src = c2.selectbox("Feed", feeds, index=1 if has_oa else 0,
                   label_visibility="collapsed")
dark = c3.toggle("Dark", value=False)
inject_tw_theme(dark_mode=dark)

@st.cache_data(ttl=15)
def load_feeds(name):
    norm = CandleNormalizer()
    if name.startswith("Kraken"):
        def _kr(iv):
            u = "https://api.kraken.com/0/public/OHLC"
            r = requests.get(u, params={"pair": "PAXGUSD",
                             "interval": iv}, timeout=15)
            r.raise_for_status()
            res = r.json()["result"]
            k = next(x for x in res if x != "last")
            rows = res[k][:-1]
            df = pd.DataFrame(rows, columns=[
                "t", "Open", "High", "Low", "Close",
                "vwap", "Volume", "cnt"])
            for col in ("Open", "High", "Low", "Close", "Volume"):
                df[col] = df[col].astype(float)
            df["timestamp"] = pd.to_datetime(
                df["t"].astype(int), unit="s", utc=True)
            return df[["timestamp", "Open", "High",
                       "Low", "Close", "Volume"]]
        m5, _ = norm.normalize(_kr(5), "KRAKEN", "M5")
        m15, _ = norm.normalize(_kr(15), "KRAKEN", "M15")
        h1, _ = norm.normalize(_kr(60), "KRAKEN", "H1")
        return (m5.tail(500).reset_index(drop=True),
                m15.tail(200).reset_index(drop=True),
                h1.tail(150).reset_index(drop=True), "PAXGUSD")
    if name.startswith("OANDA"):
        if has_oa:
            os.environ["OANDA_API_TOKEN"] = st.secrets[
                "OANDA_API_TOKEN"]
        oa = OANDAConnector("practice")
        return (oa.fetch_candles("M5", 500),
                oa.fetch_candles("M15", 200),
                oa.fetch_candles("H1", 150), "XAUUSD")
    def _yf(iv, per):
        d = yf.download("GC=F", period=per, interval=iv,
                        progress=False, auto_adjust=False)
        if isinstance(d.columns, pd.MultiIndex):
            d.columns = d.columns.get_level_values(0)
        d = d.reset_index()
        tc = "Datetime" if "Datetime" in d.columns else "Date"
        return pd.DataFrame({
            "timestamp": pd.to_datetime(d[tc], utc=True),
            "Open": d["Open"], "High": d["High"],
            "Low": d["Low"], "Close": d["Close"],
            "Volume": d["Volume"].fillna(0)
        }).dropna(subset=["Open", "High", "Low", "Close"])
    m5, _ = norm.normalize(_yf("5m", "15d"), "YAHOO_GCF", "M5")
    m15, _ = norm.normalize(_yf("15m", "15d"), "YAHOO_GCF", "M15")
    h1, _ = norm.normalize(_yf("60m", "30d"), "YAHOO_GCF", "H1")
    return (m5.tail(500).reset_index(drop=True),
            m15.tail(200).reset_index(drop=True),
            h1.tail(150).reset_index(drop=True), "GC=F")

if st.button("Refresh Live Market Data", type="primary",
             use_container_width=True):
    st.cache_data.clear()

try:
    m5, m15, h1, sym = load_feeds(src)
except Exception as exc:
    st.error(f"Feed error ({src}): {exc}")
    st.stop()

now_utc = pd.Timestamp.now(tz="UTC")
age_m = max(0, int((now_utc - m5["timestamp"].max()
                    ).total_seconds() // 60))
eng = GoldVisionSignalEngine(min_candles=30)
eng.qv = CandleQualityValidator(min_candles=30, max_intraday_gaps=15)
card = eng.generate(m5, m15, h1, instrument=sym,
                    reference_time=now_utc)
rk, cl = card["risk"], float(m5["Close"].iloc[-1])
o0 = float(m5["Open"].iloc[0])
pct = ((cl - o0) / o0) * 100.0 if o0 else 0.0
live_tag = (f"LIVE · {age_m}m ago" if age_m <= 15
            else f"STALE · {age_m // 60}h {age_m % 60}m ago")
render_tw_header(sym, cl, pct, card["direction"], feed=live_tag)

t1, t2, t3, t4 = st.tabs(["Chart", "Signal", "Indicators", "Backtest"])
with t1:
    tf = st.radio("TF", ["Line", "5m", "15m", "1H"], index=1,
                  horizontal=True, label_visibility="collapsed")
    if tf == "Line":
        render_tw_chart(m5, rk, mode="Line", dark=dark)
    else:
        df_t = m5 if tf == "5m" else (m15 if tf == "15m" else h1)
        render_tw_chart(df_t, rk, mode="Candles", dark=dark)
    render_tw_action_bar(cl, card["scores"]["bull"],
                         card["scores"]["bear"])
    v = rk["volatility_context"]
    rp = (f"{rk['entry_reference'] or '—'} / "
          f"{rk['stop_loss_reference'] or '—'} / "
          f"{rk['take_profit_reference'] or '—'}")
    render_rows_card([
        ("MTF (H1/M15/M5)", fmt_mtf(card["mtf_biases"])),
        ("Confluence (B/S)",
         f"{card['scores']['bull']} / {card['scores']['bear']}"),
        ("ATR-14", f"{v['atr_14']} ({v['regime']})"),
        ("Entry / SL / TP", rp)])
with t2:
    rr = (f"1:{rk['risk_reward_ratio']}"
          if rk["risk_reward_ratio"] else "—")
    se = ", ".join(card["supporting_evidence"]) or "—"
    ce = ", ".join(card["conflicting_evidence"]) or "—"
    render_rows_card([
        ("Decision", f"{card['direction']} ({card['signal_state']})"),
        ("Reason", card["reason"]),
        ("Risk / Reward", rr),
        ("Invalidation", rk["invalidation_condition"]),
        ("Supporting", se), ("Conflicting", ce)])
    st.caption(f"UTC: {card['timestamp_utc']} | Analysis Only")
with t3:
    ind = TechnicalIndicatorEngine().analyze(m5)
    ict = ICTEngine().analyze(m5)
    rows = [(k, str(val)) for k, val in ind["latest"].items()]
    rows += [("ICT Zone", f"{ict['zone']} ({ict['session']})"),
             ("Regime", card["market_regime"])]
    render_rows_card(rows)
with t4:
    st.caption("Chronological M5 backtest (SL-first).")
    render_rows_card([
        ("M5 Bars", str(len(m5))),
        ("M15 / H1 Bars", f"{len(m15)} / {len(h1)}")])
