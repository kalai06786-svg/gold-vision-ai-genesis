"""GOLD VISION — Volume Profile (POC, VAH, VAL)."""
import numpy as np, pandas as pd

class VolumeProfileEngine:
  def __init__(self, lookback=120, bins=24, va_pct=0.70):
    self.lb, self.nb, self.va = lookback, bins, va_pct

  def analyze(self, df: pd.DataFrame) -> dict:
    if df is None or len(df) < 25:
      return {"bias": "NEUTRAL", "poc": None, "vah": None,
              "val": None, "position": "Unavailable",
              "summary": "Not enough candles"}
    w = df.tail(self.lb).reset_index(drop=True)
    hi, lo = w["High"].to_numpy(float), w["Low"].to_numpy(float)
    op, cl = w["Open"].to_numpy(float), w["Close"].to_numpy(float)
    vol = w["Volume"].to_numpy(float)
    if (vol[-20:] > 0).sum() >= 5:
      v = pd.Series(vol).replace(0.0, np.nan).ffill()
      v = v.fillna(0.0).to_numpy(float)
    else:
      v = (np.maximum(hi - lo, 1e-6) + np.abs(cl - op)) * 100
    p0, p1 = float(lo.min()), float(hi.max())
    if p1 <= p0:
      return {"bias": "NEUTRAL", "poc": round(p0, 2),
              "vah": round(p1, 2), "val": round(p0, 2),
              "position": "Flat", "summary": f"POC {p0:.2f}"}
    ed = np.linspace(p0, p1, self.nb + 1)
    mids, h = (ed[:-1] + ed[1:]) / 2.0, np.zeros(self.nb)
    for i in range(len(w)):
      if v[i] <= 0: continue
      b0 = int(np.searchsorted(ed, lo[i], "right")) - 1
      b1 = int(np.searchsorted(ed, hi[i], "right")) - 1
      b0 = max(0, min(self.nb - 1, b0))
      b1 = max(0, min(self.nb - 1, b1))
      h[b0:b1 + 1] += v[i] / (b1 - b0 + 1)
    tot = float(h.sum())
    if tot <= 0:
      return {"bias": "NEUTRAL", "poc": None, "vah": None,
              "val": None, "position": "No Vol", "summary": "—"}
    pi = li = ri = int(np.argmax(h))
    acc, tgt = float(h[pi]), tot * self.va
    while acc < tgt and (li > 0 or ri < self.nb - 1):
      lv = h[li - 1] if li > 0 else -1.0
      rv = h[ri + 1] if ri < self.nb - 1 else -1.0
      if rv >= lv and ri < self.nb - 1:
        ri += 1; acc += float(h[ri])
      elif li > 0:
        li -= 1; acc += float(h[li])
      else: break
    poc = round(float(mids[pi]), 2)
    vah = round(float(ed[ri + 1]), 2)
    val = round(float(ed[li]), 2)
    c, o = float(cl[-1]), float(op[-1])
    nr = max((p1 - p0) / self.nb * 0.8, 0.5)
    pos = ("Above VA" if c >= vah else "Below VA" if c <= val
           else "Above POC" if c >= poc else "Below POC")
    bias = "NEUTRAL"
    if c > o and (c >= vah or abs(c - val) <= nr
                  or (c >= poc and abs(c - poc) <= nr)):
      bias = "BULLISH"
    elif c < o and (c <= val or abs(c - vah) <= nr
                    or (c <= poc and abs(c - poc) <= nr)):
      bias = "BEARISH"
    sm = f"POC {poc:.2f} | VA {val:.2f}-{vah:.2f} | {pos}"
    return {"bias": bias, "poc": poc, "vah": vah, "val": val,
            "position": pos, "summary": sm}
