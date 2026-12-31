"""GOLD VISION — 3-Part News Trade Predictor & Breakout Plan."""
import re

INV_KW = ("unemployment", "jobless", "claims", "layoff")

def parse_num(val):
  if val is None: return None
  s = str(val).strip().replace(",", "").replace("$", "")
  if not s or s in ("—", "-", "None"): return None
  mult = 1.0
  if s.endswith(("K", "k")): mult, s = 1e3, s[:-1]
  elif s.endswith(("M", "m")): mult, s = 1e6, s[:-1]
  elif s.endswith(("B", "b")): mult, s = 1e9, s[:-1]
  m = re.search(r"-?\d+(?:\.\d+)?", s)
  return float(m.group()) * mult if m else None

def is_inv(title: str) -> bool:
  t = str(title or "").lower()
  return any(k in t for k in INV_KW)

def eval_actual(title, act_s, fc_s):
  a, f = parse_num(act_s), parse_num(fc_s)
  if a is None or f is None:
    return "Enter valid numbers", "#707A8A"
  if abs(a - f) < 1e-9:
    return "NEUTRAL (Matched Forecast)", "#F59E0B"
  up = (a > f) if is_inv(title) else (a < f)
  rel = "Above" if a > f else "Below"
  if up:
    return f"GOLD UP — BUY BIAS (Actual {rel} Forecast)", "#00B578"
  return f"GOLD DOWN — SELL BIAS (Actual {rel} Forecast)", "#F1525B"

def predict_news(ev, m5_df, h1_bias, macro):
  sc, notes = 0, []
  fc = parse_num(ev.get("forecast"))
  pv = parse_num(ev.get("previous"))
  if fc is not None and pv is not None and fc != pv:
    up = (fc > pv) if is_inv(ev.get("title")) else (fc < pv)
    sc += 1 if up else -1
    notes.append("Fcst: Gold UP" if up else "Fcst: Gold DOWN")
  ml = str((macro or {}).get("lean", ""))
  if "GOLD UP" in ml: sc += 1; notes.append("Macro: Gold UP")
  elif "GOLD DOWN" in ml: sc -= 1; notes.append("Macro: Gold DOWN")
  hb = str(h1_bias or "NEUTRAL").upper()
  if hb == "BULLISH": sc += 1; notes.append("H1: Bullish")
  elif hb == "BEARISH": sc -= 1; notes.append("H1: Bearish")
  if sc >= 2: lean, col = "GOLD UP LEAN (High)", "#00B578"
  elif sc == 1: lean, col = "GOLD UP LEAN (Mild)", "#00B578"
  elif sc <= -2: lean, col = "GOLD DOWN LEAN (High)", "#F1525B"
  elif sc == -1: lean, col = "GOLD DOWN LEAN (Mild)", "#F1525B"
  else: lean, col = "MIXED — WAIT FOR RELEASE", "#F59E0B"
  w = m5_df.tail(6)
  hi = round(float(w["High"].max()), 2)
  lo = round(float(w["Low"].min()), 2)
  return {"lean": lean, "color": col,
          "notes": " | ".join(notes) or "—",
          "buy_above": round(hi + 0.5, 2),
          "sell_below": round(lo - 0.5, 2),
          "rng_hi": hi, "rng_lo": lo}

def render_news_predictor(st, render_card, events, m5, h1_b, macro):
  st.caption("News Trade Predictor (Wait 5m after spike)")
  up_ev = [e for e in (events or [])
           if e.get("mins_until", -999) >= -60]
  if not up_ev:
    st.info("No upcoming high-impact USD news this week.")
    return
  ev = up_ev[0]
  pr = predict_news(ev, m5, h1_b, macro)
  ln_h = f'<span style="color:{pr["color"]};">{pr["lean"]}</span>'
  bp = f"BUY Above {pr['buy_above']} | SELL Below {pr['sell_below']}"
  render_card([
    ("Next Event", f"{ev['title']} ({ev['time_ist']})"),
    ("Pre-News Lean", ln_h),
    ("Clues", pr["notes"]),
    ("30m News Range", f"{pr['rng_lo']} to {pr['rng_hi']}"),
    ("Post-News Plan", bp)])
  act = st.text_input("Type Actual Number at Release",
    placeholder=f"Forecast is {ev.get('forecast', '—')}",
    key="news_act_in")
  if act.strip():
    msg, col = eval_actual(ev["title"], act, ev.get("forecast"))
    st.markdown(f'<div style="padding:8px 12px;border-radius:10px;'
      f'font-weight:800;color:{col};border:1px solid {col}55;">'
      f'{msg}</div>', unsafe_allow_html=True)
