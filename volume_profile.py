"""GOLD VISION — Volume Profile (POC, VAH, VAL + Buy/Sell Bins)."""
import numpy as np, pandas as pd

class VolumeProfileEngine:
  def __init__(self, lookback=120, bins=24, va_pct=0.70):
    self.lb, self.nb, self.va = lookback, bins, va_pct

  def analyze(self, df: pd.DataFrame) -> dict:
    empty = {"bias": "NEUTRAL", "poc": None, "vah": None,
             "val": None, "position": "Unavailable",
             "summary": "Not enough candles", "bins": []}
    if df is None or len(df) < 25: return empty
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
      empty.update({"poc": round(p0, 2), "vah": round(p1, 2),
                    "val": round(p0, 2), "position": "Flat",
                    "summary": f"POC {p0:.2f}"})
      return empty
    ed = np.linspace(p0, p1, self.nb + 1)
    mids = (ed[:-1] + ed[1:]) / 2.0
    uh, dh = np.zeros(self.nb), np.zeros(self.nb)
    for i in range(len(w)):
      if v[i] <= 0: continue
      b0 = max(0, min(self.nb - 1,
                      int(np.searchsorted(ed, lo[i], "right")) - 1))
      b1 = max(0, min(self.nb - 1,
                      int(np.searchsorted(ed, hi[i], "right")) - 1))
      share = v[i] / (b1 - b0 + 1)
      if cl[i] >= op[i]: uh[b0:b1 + 1] += share
      else: dh[b0:b1 + 1] += share
    h = uh + dh
    tot = float(h.sum())
    if tot <= 0: return empty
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
    nr = max((vah - val) * 0.25, 0.8)
    pos = ("Above VA" if c >= vah else "Below VA" if c <= val
           else "Above POC" if c >= poc else "Below POC")
    bias = "NEUTRAL"
    if c > o and (abs(c - val) <= nr or abs(c - poc) <= nr):
      bias = "BULLISH"
    elif c < o and (abs(c - vah) <= nr or abs(c - poc) <= nr):
      bias = "BEARISH"
    bins = [{"p0": round(float(ed[k]), 2),
             "p1": round(float(ed[k + 1]), 2),
             "up": round(float(uh[k]), 1),
             "dn": round(float(dh[k]), 1),
             "va": bool(li <= k <= ri)} for k in range(self.nb)]
    sm = f"POC {poc:.2f} | VA {val:.2f}-{vah:.2f} | {pos}"
    return {"bias": bias, "poc": poc, "vah": vah, "val": val,
            "position": pos, "summary": sm, "bins": bins}
