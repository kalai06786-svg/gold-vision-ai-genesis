"""GOLD VISION AI GENESIS — TradingView-Style 4-Page Mobile Terminal."""
import os, sys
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
from ui_components import inject_tv_theme, render_ticker_bar, render_row, fmt_mtf, build_tv_chart

LOGO = ROOT / "logo.png"
st.set_page_config(page_title="GOLD VISION", page_icon=str(LOGO) if LOGO.is_file() else None, layout="centered")
inject_tv_theme()

h1_c, h2_c = st.columns([1, 6])
if LOGO.is_file(): h1_c.image(str(LOGO), width=42)
src = h2_c.selectbox("Feed", ["Yahoo GC=F (Free Proxy)", "OANDA Practice (XAUUSD)"], label_visibility="collapsed")

@st.cache_data(ttl=30)
def load_feeds(feed_name):
    norm = CandleNormalizer()
    if feed_name.startswith("OANDA"):
        if "OANDA_API_TOKEN" in st.secrets: os.environ["OANDA_API_TOKEN"] = st.secrets["OANDA_API_TOKEN"]
        oa = OANDAConnector("practice")
        return oa.fetch_candles("M5", 500), oa.fetch_candles("M15", 200), oa.fetch_candles("H1", 150), "XAUUSD"
    def _yf(iv, per):
        d = yf.download("GC=F", period=per, interval=iv, progress=False, auto_adjust=False)
        if isinstance(d.columns, pd.MultiIndex): d.columns = d.columns.get_level_values(0)
        d = d.reset_index(); tc = "Datetime" if "Datetime" in d.columns else "Date"
        return pd.DataFrame({"timestamp": pd.to_datetime(d[tc], utc=True), "Open": d["Open"],
                             "High": d["High"], "Low": d["Low"], "Close": d["Close"],
                             "Volume": d["Volume"].fillna(0)}).dropna(subset=["Open", "High", "Low", "Close"])
    m5, _ = norm.normalize(_yf("5m", "15d"), "YAHOO_GCF", "M5")
    m15, _ = norm.normalize(_yf("15m", "15d"), "YAHOO_GCF", "M15")
    h1, _ = norm.normalize(_yf("60m", "30d"), "YAHOO_GCF", "H1")
    return m5.tail(500).reset_index(drop=True), m15.tail(200).reset_index(drop=True), h1.tail(150).reset_index(drop=True), "GC=F"

if st.button("Refresh Market Data", type="primary", use_container_width=True):
    st.cache_data.clear()

m5, m15, h1, sym = load_feeds(src)
eng = GoldVisionSignalEngine(min_candles=30)
eng.qv = CandleQualityValidator(min_candles=30, max_intraday_gaps=15)
card = eng.generate(m5, m15, h1, reference_time=m5["timestamp"].max() + pd.Timedelta(minutes=2), instrument=sym)
rk, close = card["risk"], float(m5["Close"].iloc[-1])
pct = ((close - float(m5["Open"].iloc[0])) / float(m5["Open"].iloc[0])) * 100.0
render_ticker_bar(sym, close, pct, card["direction"])

t_chart, t_sig, t_ind, t_bt = st.tabs(["Chart", "Signal", "Indicators", "Backtest"])
with t_chart:
    tf = st.radio("TF", ["5m", "15m", "1H"], horizontal=True, label_visibility="collapsed")
    df_tf = m5 if tf == "5m" else (m15 if tf == "15m" else h1)
    st.plotly_chart(build_tv_chart(df_tf, rk), use_container_width=True, config={"displayModeBar": False})
    render_row("MTF Structure (H1 / M15 / M5)", fmt_mtf(card["mtf_biases"]))
    render_row("Confluence Score (Bull / Bear)", f"{card['scores']['bull']} / {card['scores']['bear']}")
    render_row("ATR-14 Volatility", f"{rk['volatility_context']['atr_14']} ({rk['volatility_context']['regime']})")
    render_row("Risk Plan (Entry / SL / TP)", f"{rk['entry_reference'] or '—'} / {rk['stop_loss_reference'] or '—'} / {rk['take_profit_reference'] or '—'}")
with t_sig:
    render_row("Decision", f"{card['direction']} ({card['signal_state']})")
    render_row("Reason", card["reason"])
    render_row("Risk / Reward", f"1:{rk['risk_reward_ratio']}" if rk["risk_reward_ratio"] else "—")
    render_row("Invalidation", rk["invalidation_condition"])
    render_row("Supporting", ", ".join(card["supporting_evidence"]) or "None")
    render_row("Conflicting", ", ".join(card["conflicting_evidence"]) or "None")
    st.caption(f"UTC: {card['timestamp_utc']} | Analysis Only — No Live Orders")
with t_ind:
    ind, ict = TechnicalIndicatorEngine().analyze(m5), ICTEngine().analyze(m5)
    for k, v in ind["latest"].items(): render_row(k, str(v))
    render_row("ICT Zone / Session", f"{ict['zone']} ({ict['session']})")
    render_row("Market Regime", card["market_regime"])
with t_bt:
    st.caption("Chronological backtesting runs on real closed M5 candles (next-bar Open entry, conservative SL-first). Past results do not prove future profit.")
    render_row("Loaded M5 Bars", str(len(m5)))
    render_row("Loaded M15 / H1 Bars", f"{len(m15)} / {len(h1)}")
