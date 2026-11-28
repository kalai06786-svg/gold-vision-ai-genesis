"""TradingView Lightweight Charts (60 FPS touch zoom/pan) + MT5 dark UI."""
import json
import streamlit as st
import streamlit.components.v1 as components

TV_CSS = """<style>
.stApp{background:#0B0E14;color:#D1D4DC;}
.tv-bar{display:flex;justify-content:space-between;align-items:center;
  background:#141821;border:1px solid #232A36;padding:10px 12px;border-radius:6px;margin-bottom:8px;}
.tv-sym{font-size:1.05rem;font-weight:700;color:#FFF;}
.tv-px{font-size:1.05rem;font-weight:600;color:#F8FAFC;margin-left:8px;}
.tv-pill{padding:3px 10px;border-radius:4px;font-size:.78rem;font-weight:700;}
.tv-row{display:flex;justify-content:space-between;align-items:center;
  padding:8px 4px;border-bottom:1px solid #1F2633;font-size:.85rem;}
.tv-k{color:#848E9C;} .tv-v{color:#EAECEF;font-weight:600;}
div.stButton>button[kind="primary"]{background:#2962FF;color:#FFF;border:none;border-radius:6px;font-weight:600;}
</style>"""

def inject_tv_theme(): st.markdown(TV_CSS, unsafe_allow_html=True)

def render_ticker_bar(sym, close, pct, sig):
    pcol = "#00C853" if pct >= 0 else "#FF1744"
    scol = "#00C853" if sig == "BUY" else ("#FF1744" if sig == "SELL" else "#F59E0B")
    st.markdown(f"""<div class="tv-bar"><div><span class="tv-sym">{sym}</span>
      <span class="tv-px">{close:.2f}</span><span style="color:{pcol};font-size:.84rem;margin-left:6px;">{pct:+.2f}%</span></div>
      <span class="tv-pill" style="background:{scol}22;color:{scol};border:1px solid {scol}66;">{sig}</span></div>""", unsafe_allow_html=True)

def render_row(label, value_html):
    st.markdown(f'<div class="tv-row"><span class="tv-k">{label}</span><span class="tv-v">{value_html}</span></div>', unsafe_allow_html=True)

def fmt_mtf(biases):
    tag = lambda tf: f'<span style="color:{"#00C853" if biases.get(tf)=="BULLISH" else ("#FF1744" if biases.get(tf)=="BEARISH" else "#848E9C")};">{biases.get(tf,"NEUTRAL")}</span>'
    return f"{tag('H1')} / {tag('M15')} / {tag('M5')}"

def render_tv_chart(df, risk=None):
    w = df.tail(300).drop_duplicates(subset=["timestamp"]).sort_values("timestamp").reset_index(drop=True)
    ema = w["Close"].ewm(span=20, adjust=False).mean()
    ts_s = (w["timestamp"].astype("int64") // 10**9).tolist()
    candles = [{"time": t, "open": round(float(o), 2), "high": round(float(h), 2),
                "low": round(float(l), 2), "close": round(float(c), 2)}
               for t, o, h, l, c in zip(ts_s, w["Open"], w["High"], w["Low"], w["Close"])]
    ema_d = [{"time": t, "value": round(float(v), 2)} for t, v in zip(ts_s, ema)]
    vol_d = [{"time": t, "value": float(v), "color": "#00C85355" if c >= o else "#FF174455"}
             for t, o, c, v in zip(ts_s, w["Open"], w["Close"], w["Volume"])]
    lines = []
    if risk and risk.get("risk_approved"):
        for lbl, k, col in (("Entry", "entry_reference", "#2979FF"), ("SL", "stop_loss_reference", "#FF1744"), ("TP", "take_profit_reference", "#00C853")):
            if risk.get(k): lines.append({"price": float(risk[k]), "color": col, "title": lbl})
    html = f"""<div id="tv" style="width:100%;height:410px;background:#000;"></div>
    <script src="https://unpkg.com/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js"></script>
    <script>
      const el=document.getElementById('tv');
      const ch=LightweightCharts.createChart(el,{{width:el.clientWidth,height:410,
        layout:{{background:{{color:'#000000'}},textColor:'#9CA3AF'}},
        grid:{{vertLines:{{color:'#1C222D'}},horzLines:{{color:'#1C222D'}}}},
        timeScale:{{timeVisible:true,secondsVisible:false,borderColor:'#2A2E39'}},
        rightPriceScale:{{borderColor:'#2A2E39'}},handleScroll:true,handleScale:true}});
      const cs=ch.addCandlestickSeries({{upColor:'#00C853',downColor:'#FF1744',borderVisible:false,wickUpColor:'#00C853',wickDownColor:'#FF1744'}});
      const cd={json.dumps(candles)}; cs.setData(cd);
      const em=ch.addLineSeries({{color:'#2979FF',lineWidth:1.5,priceLineVisible:false}}); em.setData({json.dumps(ema_d)});
      const vl=ch.addHistogramSeries({{priceFormat:{{type:'volume'}},priceScaleId:''}});
      vl.priceScale().applyOptions({{scaleMargins:{{top:0.82,bottom:0}}}}); vl.setData({json.dumps(vol_d)});
      {json.dumps(lines)}.forEach(l=>cs.createPriceLine({{price:l.price,color:l.color,lineWidth:1,lineStyle:2,axisLabelVisible:true,title:l.title}}));
      ch.timeScale().setVisibleLogicalRange({{from:Math.max(0,cd.length-45),to:cd.length+2}});
      new ResizeObserver(()=>ch.applyOptions({{width:el.clientWidth}})).observe(el);
    </script>"""
    components.html(html, height=416)
