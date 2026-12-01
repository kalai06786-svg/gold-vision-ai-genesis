"""GOLD VISION AI GENESIS — Standalone Mobile Streamlit App."""

import os, sys
from pathlib import Path
import pandas as pd, streamlit as st, yfinance as yf

ROOT = Path(__file__).resolve().parent
for p in (str(ROOT), str(ROOT / "smc_ict")):
    if p not in sys.path: sys.path.insert(0, p)

from data.providers.oanda import OANDAConnector
from data.normalisation.normalizer import CandleNormalizer
from data.validation.quality_validator import CandleQualityValidator
from signal_engine.signal_generator import GoldVisionSignalEngine

st.set_page_config(
    page_title="GOLD VISION AI GENESIS",
    page_icon="/content/drive/MyDrive/GOLD_VISION_AI_GENESIS/assets/gold vision.png",
    layout="centered"
)
st.title("GOLD VISION AI GENESIS")
st.caption("XAUUSD / Gold M5 Decision Support — Analysis Only")

mode = st.radio("Data Source", [
    "Yahoo GC=F (Free Proxy)", "OANDA Practice (XAUUSD Spot)"
])

def _yf(iv, per):
    d = yf.download("GC=F", period=per, interval=iv, progress=False, auto_adjust=False)
    if isinstance(d.columns, pd.MultiIndex): d.columns = d.columns.get_level_values(0)
    d = d.reset_index(); tc = "Datetime" if "Datetime" in d.columns else "Date"
    return pd.DataFrame({
        "timestamp": pd.to_datetime(d[tc], utc=True), "Open": d["Open"],
        "High": d["High"], "Low": d["Low"], "Close": d["Close"],
        "Volume": d["Volume"].fillna(0),
    }).dropna(subset=["Open", "High", "Low", "Close"])

if st.button("Analyze Gold Now", type="primary", use_container_width=True):
    with st.spinner("Running M5 / M15 / H1 engines..."):
        norm = CandleNormalizer()
        if mode.startswith("OANDA"):
            if "OANDA_API_TOKEN" in st.secrets:
                os.environ["OANDA_API_TOKEN"] = st.secrets["OANDA_API_TOKEN"]
            oa = OANDAConnector(environment="practice")
            m5, m15, h1 = oa.fetch_candles("M5", 500), oa.fetch_candles("M15", 200), oa.fetch_candles("H1", 150)
            inst = "OANDA:XAUUSD"
        else:
            m5, _ = norm.normalize(_yf("5m", "15d"), "YAHOO_GCF", "M5")
            m15, _ = norm.normalize(_yf("15m", "15d"), "YAHOO_GCF", "M15")
            h1, _ = norm.normalize(_yf("60m", "30d"), "YAHOO_GCF", "H1")
            inst = "GC=F (Gold Proxy)"
        eng = GoldVisionSignalEngine(min_candles=30)
        eng.qv = CandleQualityValidator(min_candles=30, max_intraday_gaps=15)
        w5 = m5.tail(500).reset_index(drop=True)
        c = eng.generate(w5, m15.tail(200).reset_index(drop=True),
                         h1.tail(150).reset_index(drop=True),
                         reference_time=w5["timestamp"].max() + pd.Timedelta(minutes=2),
                         instrument=inst)
        rk, sig = c["risk"], c["direction"]
        (st.success if sig == "BUY" else st.error if sig == "SELL" else st.warning)(
            f"### {sig} ({c['signal_state']}) — {c['reason']}")
        a, b, d = st.columns(3)
        a.metric("Close", f"{w5['Close'].iloc[-1]:.2f}")
        b.metric("Bull", c["scores"]["bull"]); d.metric("Bear", c["scores"]["bear"])
        st.write("**MTF:**", c["mtf_biases"], "| **Regime:**", c["market_regime"])
        st.write("**Entry:**", rk["entry_reference"], "| **SL:**", rk["stop_loss_reference"],
                 "| **TP:**", rk["take_profit_reference"], "| **R:R:**", rk["risk_reward_ratio"])
        st.write("**Invalidation:**", rk["invalidation_condition"])
        st.write("**Support:**", c["supporting_evidence"], "| **Conflict:**", c["conflicting_evidence"])
        st.caption(f"UTC: {c['timestamp_utc']} | {c['execution_mode']}")
