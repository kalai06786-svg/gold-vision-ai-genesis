"""GOLD VISION — Trade W Mobile & Web Chart UI."""
import json
import streamlit as st
import streamlit.components.v1 as components

def inject_tw_theme(dark_mode=False):
    if dark_mode:
        bg, cd, bd = "#0B0E14", "#12161F", "#222936"
        tx, mu, tb = "#EAECEF", "#848E9C", "#161B26"
    else:
        bg, cd, bd = "#F5F7FA", "#FFFFFF", "#E8ECF0"
        tx, mu, tb = "#1E2329", "#707A8A", "#FFFFFF"
    st.markdown(f"""<style>
.stApp{{background:{bg};color:{tx};}}
.block-container{{padding-top:.7rem;max-width:520px;}}
.tw-hdr{{display:flex;justify-content:space-between;
 align-items:center;background:{cd};border:1px solid {bd};
 border-radius:12px;padding:12px 14px;margin-bottom:10px;}}
.tw-sym{{font-size:1.1rem;font-weight:800;color:{tx};}}
.tw-sub{{font-size:.72rem;color:{mu};margin-left:6px;}}
.tw-px{{font-size:1.35rem;font-weight:800;color:{tx};}}
.tw-pct{{font-size:.82rem;font-weight:700;margin-left:8px;}}
.tw-sig{{padding:5px 12px;border-radius:999px;
 font-size:.78rem;font-weight:800;}}
.tw-act{{position:relative;display:grid;gap:10px;
 grid-template-columns:1fr 1fr;margin:10px 0 4px;}}
.tw-sell,.tw-buy{{border-radius:10px;padding:10px 14px;
 color:#FFF;display:flex;flex-direction:column;}}
.tw-sell{{background:#F1525B;align-items:flex-start;}}
.tw-buy{{background:#00B578;align-items:flex-end;}}
.tw-lbl{{font-size:.7rem;font-weight:700;opacity:.92;}}
.tw-bpx{{font-size:1.15rem;font-weight:800;}}
.tw-sc{{font-size:.68rem;opacity:.9;}}
.tw-sp{{position:absolute;left:50%;top:50%;
 transform:translate(-50%,-50%);background:{cd};color:{tx};
 border:2px solid {bd};border-radius:999px;
 padding:4px 10px;font-size:.72rem;font-weight:800;}}
.tw-note{{text-align:center;font-size:.7rem;color:{mu};
 margin-bottom:10px;}}
.tw-card{{background:{cd};border:1px solid {bd};
 border-radius:12px;padding:4px 14px;margin-bottom:10px;}}
.tw-row{{display:flex;justify-content:space-between;
 padding:9px 0;border-bottom:1px solid {bd};font-size:.84rem;}}
.tw-row:last-child{{border-bottom:none;}}
.tw-k{{color:{mu};}} .tw-v{{color:{tx};font-weight:700;}}
div[role="radiogroup"]{{background:{tb};border:1px solid {bd};
 border-radius:10px;padding:4px 6px;gap:4px;}}
div.stButton>button[kind="primary"]{{background:#00B578;
 color:#FFF;border:none;border-radius:10px;font-weight:700;}}
div[role="radiogroup"] p, div[role="radiogroup"] label, div[data-testid="stToggle"] p{{color:{tx}!important;font-weight:700!important;}}
.stTabs button[data-baseweb="tab"] p{{color:{mu}!important;font-weight:700!important;}}
.stTabs button[aria-selected="true"] p{{color:#00B578!important;}}
</style>""", unsafe_allow_html=True)

def render_tw_header(sym, close, pct, sig, feed=""):
    pc = "#00B578" if pct >= 0 else "#F1525B"
    ar = "▲" if pct >= 0 else "▼"
    sc = ("#00B578" if sig == "BUY"
          else ("#F1525B" if sig == "SELL" else "#F59E0B"))
    bull_svg = (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="#00B578">'
        '<path d="M4 3c0 3 1.5 5.2 4 6.2L6.5 13 9 20h6l2.5-7L16 9.2'
        'c2.5-1 4-3.2 4-6.2-1.8 2.2-3.8 3.2-6 3.5h-4C7.8 6.2 5.8 5.2'
        ' 4 3zm5.5 9a1.2 1.2 0 1 1 0 2.4 1.2 1.2 0 0 1 0-2.4zm5 0'
        'a1.2 1.2 0 1 1 0 2.4 1.2 1.2 0 0 1 0-2.4z"/></svg>')
    bear_svg = (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="#F1525B">'
        '<path d="M6.5 4A3.5 3.5 0 0 0 3 7.5c0 1.2.6 2.2 1.5 2.8A7.5'
        ' 7.5 0 0 0 12 20a7.5 7.5 0 0 0 7.5-9.7A3.5 3.5 0 1 0 14.8 6'
        'a7.6 7.6 0 0 0-5.6 0A3.5 3.5 0 0 0 6.5 4zM9.2 11a1.1 1.1 0'
        ' 1 1 0 2.2 1.1 1.1 0 0 1 0-2.2zm5.6 0a1.1 1.1 0 1 1 0 2.2'
        ' 1.1 1.1 0 0 1 0-2.2zM12 14.2c1.2 0 2.2.7 2.2 1.6S13.2 17.5'
        ' 12 17.5s-2.2-.8-2.2-1.7.9-1.6 2.2-1.6z"/></svg>')
    ico = bull_svg if sig == "BUY" else (bear_svg if sig == "SELL" else "")
    sb = f'<span class="tw-sub">{feed}</span>' if feed else ""
    st.markdown(
        f'<div class="tw-hdr"><div>'
        f'<div><span class="tw-sym">{sym}</span>{sb}</div>'
        f'<div><span class="tw-px">{close:,.2f}</span>'
        f'<span class="tw-pct" style="color:{pc};">'
        f'{ar} {pct:+.2f}%</span></div></div>'
        f'<span class="tw-sig" style="display:inline-flex;'
        f'align-items:center;gap:6px;background:{sc}1F;'
        f'color:{sc};border:1px solid {sc}55;">{ico}{sig}</span>'
        f'</div>', unsafe_allow_html=True)

def render_tw_action_bar(close, bull, bear, sp=0.25):
    s_px, b_px = close - sp / 2.0, close + sp / 2.0
    st.markdown(
        f'<div class="tw-act"><div class="tw-sell">'
        f'<span class="tw-lbl">SELL REF</span>'
        f'<span class="tw-bpx">{s_px:,.2f}</span>'
        f'<span class="tw-sc">Bear: {bear}</span></div>'
        f'<div class="tw-buy">'
        f'<span class="tw-lbl">BUY REF</span>'
        f'<span class="tw-bpx">{b_px:,.2f}</span>'
        f'<span class="tw-sc">Bull: {bull}</span></div>'
        f'<div class="tw-sp">{sp:.2f}</div></div>'
        f'<div class="tw-note">'
        f'Analysis Only — No Live Orders</div>',
        unsafe_allow_html=True)

def render_rows_card(rows):
    h = "".join(
        f'<div class="tw-row"><span class="tw-k">{k}</span>'
        f'<span class="tw-v">{v}</span></div>'
        for k, v in rows)
    st.markdown(f'<div class="tw-card">{h}</div>',
                unsafe_allow_html=True)

def render_row(k, v): render_rows_card([(k, v)])

def fmt_mtf(b):
    def t(tf):
        v = b.get(tf, "NEUTRAL")
        c = ("#00B578" if v == "BULLISH"
             else ("#F1525B" if v == "BEARISH" else "#707A8A"))
        return f'<span style="color:{c};">{v}</span>'
    return f"{t('H1')} / {t('M15')} / {t('M5')}"

def render_tw_chart(df, risk=None, mode="Candles", dark=False,
                    ws_key="", tf_sec=300, sr=None, vp=None):
    w = (df.tail(300).drop_duplicates(subset=["timestamp"])
         .sort_values("timestamp").reset_index(drop=True))
    ts = [int(t.timestamp()) for t in w["timestamp"]]
    cs = w["Close"].astype(float)
    m5 = cs.rolling(5, min_periods=1).mean()
    m10 = cs.rolling(10, min_periods=1).mean()
    m30 = cs.rolling(30, min_periods=1).mean()
    cd = [{"time": t, "open": round(float(o), 2),
           "high": round(float(h), 2), "low": round(float(l), 2),
           "close": round(float(c), 2)}
          for t, o, h, l, c in zip(
              ts, w["Open"], w["High"], w["Low"], w["Close"])]
    ld = [{"time": t, "value": round(float(c), 2)}
          for t, c in zip(ts, cs)]
    d5 = [{"time": t, "value": round(float(v), 2)}
          for t, v in zip(ts, m5)]
    d10 = [{"time": t, "value": round(float(v), 2)}
           for t, v in zip(ts, m10)]
    vs = w["Volume"].astype(float)
    if (vs.tail(20) > 0).sum() < 5:
        rng = (w["High"] - w["Low"]).abs()
        vs = (rng + (w["Close"] - w["Open"]).abs()) * 100
    vd = [{"time": t, "value": round(float(v), 1),
        "color": "rgba(0,181,120,0.45)" if c >= o
        else "rgba(241,82,91,0.45)"}
        for t, o, c, v in zip(
            ts, w["Open"], w["Close"], vs)]
    d30 = [{"time": t, "value": round(float(v), 2)}
           for t, v in zip(ts, m30)]
    ls = []
    if risk and risk.get("risk_approved"):
        for lb, k, col in (
            ("Entry", "entry_reference", "#2979FF"),
            ("SL", "stop_loss_reference", "#F1525B"),
            ("TP", "take_profit_reference", "#00B578"),
        ):
            if risk.get(k):
                ls.append({"price": float(risk[k]),
                           "color": col, "title": lb})
    if sr:
        if sr.get("support"):
            ls.append({"price": float(sr["support"]),
                       "color": "#00B578", "title": "SUP"})
        if sr.get("resistance"):
            ls.append({"price": float(sr["resistance"]),
                       "color": "#F1525B", "title": "RES"})
    if vp:
        for k, col, lb in (("poc", "#F1525B", "POC"),
            ("vah", "#8B5CF6", "VAH"), ("val", "#8B5CF6", "VAL")):
            if vp.get(k):
                ls.append({"price": float(vp[k]),
                           "color": col, "title": lb})
    bg = "#12161F" if dark else "#FFFFFF"
    tx = "#9CA3AF" if dark else "#707A8A"
    gd = "#1D2432" if dark else "#F1F3F6"
    bd = "#222936" if dark else "#E8ECF0"
    is_l = (mode == "Line")
    lg = "" if is_l else (
        f'<div style="position:absolute;top:8px;left:10px;'
        f'z-index:9;font:600 11px sans-serif;display:flex;'
        f'gap:8px;background:{bg}CC;padding:2px 6px;'
        f'border-radius:4px;">'
        f'<span style="color:#9C27B0;">MA5:{m5.iloc[-1]:.2f}</span>'
        f'<span style="color:#00BCD4;">MA10:{m10.iloc[-1]:.2f}</span>'
        f'<span style="color:#FF9800;">MA30:{m30.iloc[-1]:.2f}</span>'
        f'</div>')
    ws_dot = (
        f'<div id="wsd" style="position:absolute;top:28px;left:10px;'
        f'z-index:9;font:700 10px sans-serif;color:#707A8A;'
        f'background:{bg}CC;padding:2px 6px;border-radius:99px;">'
        f'● STREAM</div>') if ws_key else ""
    url = ("https://unpkg.com/lightweight-charts@4.2.0/dist/"
           "lightweight-charts.standalone.production.js")
    html = f"""<div style="position:relative;height:395px;
 background:{bg};border:1px solid {bd};border-radius:12px;">
 {lg}{ws_dot}<div id="twc" style="width:100%;height:395px;"></div>
 <canvas id="vpc" style="position:absolute;top:0;left:0;width:100%;height:395px;pointer-events:none;z-index:4;"></canvas>
 </div><script src="{url}"></script><script>
 const el=document.getElementById('twc');
 const ch=LightweightCharts.createChart(el,{{
  width:el.clientWidth,height:395,
  layout:{{background:{{color:'{bg}'}},textColor:'{tx}'}},
  grid:{{vertLines:{{color:'{gd}'}},horzLines:{{color:'{gd}'}}}},
  timeScale:{{timeVisible:true,secondsVisible:false}},
  handleScroll:true,handleScale:true}});
 const isL={json.dumps(is_l)}, cd={json.dumps(cd)},
  ld={json.dumps(ld)}, ls={json.dumps(ls)};
 let s, lastC=cd.length?cd[cd.length-1]:null;
 if(isL){{s=ch.addAreaSeries({{lineColor:'#00B578',lineWidth:2,
  topColor:'rgba(0,181,120,0.28)',
  bottomColor:'rgba(0,181,120,0)'}});s.setData(ld);}}
 else{{s=ch.addCandlestickSeries({{upColor:'#00B578',
  downColor:'#F1525B',borderVisible:false,
  wickUpColor:'#00B578',wickDownColor:'#F1525B'}});
  s.setData(cd);
  const opt=(c)=>({{color:c,lineWidth:1.2,
   priceLineVisible:false,lastValueVisible:false}});
  ch.addLineSeries(opt('#9C27B0')).setData({json.dumps(d5)});
  ch.addLineSeries(opt('#00BCD4')).setData({json.dumps(d10)});
  ch.addLineSeries(opt('#FF9800')).setData({json.dumps(d30)});
  s.priceScale().applyOptions(
    {{scaleMargins:{{top:0.08,bottom:0.24}}}});
  const vh=ch.addHistogramSeries(
    {{priceFormat:{{type:'volume'}},priceScaleId:''}});
  vh.priceScale().applyOptions(
    {{scaleMargins:{{top:0.78,bottom:0}}}});
  vh.setData({json.dumps(vd)});}}
 ls.forEach(l=>s.createPriceLine({{price:l.price,color:l.color,
  lineWidth:1,lineStyle:2,axisLabelVisible:true,title:l.title}}));
 const n=isL?ld.length:cd.length;
 ch.timeScale().setVisibleLogicalRange({{
  from:Math.max(0,n-48),to:n+3}});
  const vpb={json.dumps((vp or {}).get("bins") or [])};
 function drawVP(){{
  const cv=document.getElementById("vpc");
  if(!cv||!vpb.length||isL) return;
  const dpr=window.devicePixelRatio||1;
  const W=el.clientWidth, H=395;
  cv.width=W*dpr; cv.height=H*dpr;
  const ctx=cv.getContext("2d");
  ctx.setTransform(dpr,0,0,dpr,0,0);
  ctx.clearRect(0,0,W,H);
  let mx=1; vpb.forEach(b=>{{mx=Math.max(mx,b.up+b.dn);}});
  const maxW=W*0.32;
  vpb.forEach(b=>{{
   const y1=s.priceToCoordinate(b.p1);
   const y0=s.priceToCoordinate(b.p0);
   if(y1===null||y0===null) return;
   const tp=Math.min(y1,y0);
   const bh=Math.max(2,Math.abs(y0-y1)-1);
   const uw=(b.up/mx)*maxW, dw=(b.dn/mx)*maxW;
   const a=b.va?0.78:0.26;
   ctx.fillStyle=`rgba(66,165,245,${{a}})`;
   ctx.fillRect(4,tp,uw,bh);
   ctx.fillStyle=`rgba(255,202,40,${{a}})`;
   ctx.fillRect(4+uw,tp,dw,bh);
  }});
 }}
 setTimeout(drawVP,60);
 ch.timeScale().subscribeVisibleLogicalRangeChange(drawVP);
 el.addEventListener("wheel",()=>setTimeout(drawVP,40));
 el.addEventListener("pointerup",()=>setTimeout(drawVP,40));
 new ResizeObserver(()=>{{ch.applyOptions({{
  width:el.clientWidth}});drawVP();}}).observe(el);
 const wk={json.dumps(ws_key)}, step={int(tf_sec)};
 if(wk){{
  const dot=document.getElementById('wsd');
  const ws=new WebSocket(
   'wss://ws.twelvedata.com/v1/quotes/price?apikey='+wk);
  ws.onopen=()=>{{
   ws.send(JSON.stringify({{action:'subscribe',
    params:{{symbols:'XAU/USD'}}}}));
   if(dot){{dot.style.color='#00B578';dot.textContent='● LIVE WS';}}
  }};
  ws.onmessage=(ev)=>{{
   const d=JSON.parse(ev.data);
   if(d.event!=='price'||!d.price) return;
   const px=parseFloat(d.price);
   const t=Math.floor((d.timestamp||Date.now()/1000)/step)*step;
   if(isL){{s.update({{time:t,value:px}});}}
   else{{
    if(!lastC||t>lastC.time){{
     lastC={{time:t,open:px,high:px,low:px,close:px}};
    }}else{{
     lastC={{time:lastC.time,open:lastC.open,
      high:Math.max(lastC.high,px),
      low:Math.min(lastC.low,px),close:px}};
    }}
    s.update(lastC);
   }}
  }};
  ws.onerror=()=>{{if(dot) dot.textContent='○ WS OFF';}};
 }}
 </script>"""
    components.html(html, height=402)

inject_tv_theme = inject_tw_theme
render_ticker_bar = render_tw_header
render_tv_chart = render_tw_chart
