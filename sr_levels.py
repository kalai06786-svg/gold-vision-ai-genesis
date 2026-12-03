"""Support & Resistance detector (closed bars, ATR-scaled)."""
import numpy as np, pandas as pd

def _cluster(vals, tol):
    zones = []
    for v in sorted(vals):
        if zones and abs(v - zones[-1][0]) <= tol:
            avg, cnt = zones[-1]
            zones[-1] = ((avg * cnt + v) / (cnt + 1), cnt + 1)
        else: zones.append((v, 1))
    return zones

def _retest(h, l, c, lvls, atr):
    if len(c) < 14: return None, None
    for lv in lvls:
        was_lo = np.min(c[-12:-3]) < lv - 0.15 * atr
        brk_up = np.max(c[-10:-1]) > lv + 0.15 * atr
        tch_up = l[-1] <= lv + 0.35 * atr and c[-1] > lv
        if was_lo and brk_up and tch_up and c[-1] > c[-2]:
            return "BULLISH", "Breakout Retest (UP)"
        was_hi = np.max(c[-12:-3]) > lv + 0.15 * atr
        brk_dn = np.min(c[-10:-1]) < lv - 0.15 * atr
        tch_dn = h[-1] >= lv - 0.35 * atr and c[-1] < lv
        if was_hi and brk_dn and tch_dn and c[-1] < c[-2]:
            return "BEARISH", "Breakdown Retest (DOWN)"
    return None, None

class SupportResistanceEngine:
    """Finds strong Support/Resistance zones (2+ touches)."""
    def analyze(self, df: pd.DataFrame):
        if df is None or len(df) < 30:
            return {"support": None, "resistance": None,
                    "bias": "NEUTRAL", "zone": "No levels",
                    "summary": "—"}
        w = df.tail(300).reset_index(drop=True)
        h, l, c = (w[k].to_numpy(float)
                   for k in ("High", "Low", "Close"))
        tr = np.maximum(
            h[1:] - l[1:],
            np.maximum(np.abs(h[1:] - c[:-1]),
                       np.abs(l[1:] - c[:-1])))
        atr = max(float(np.mean(tr[-14:])), 0.1)
        hi = [float(h[i]) for i in range(3, len(h) - 3)
              if h[i] >= np.max(h[i - 3:i + 4])]
        lo = [float(l[i]) for i in range(3, len(l) - 3)
              if l[i] <= np.min(l[i - 3:i + 4])]
        tol = max(0.8 * atr, 1.5)
        rz, sz = _cluster(hi, tol), _cluster(lo, tol)
        px = float(c[-1])
        lo_z = [z for z in sz if z[0] < px]
        hi_z = [z for z in rz if z[0] > px]
        sup = round(max(lo_z)[0], 2) if lo_z else None
        res = round(min(hi_z)[0], 2) if hi_z else None
        strong = [z[0] for z in rz + sz if z[1] >= 2]
        rb, rz_t = _retest(h, l, c, strong, atr)
        bias, zone = rb or "NEUTRAL", rz_t or "Mid-Range"
        if rb: pass
        elif sup and abs(px - sup) <= 0.6 * atr and c[-1] > c[-2]:
            bias, zone = "BULLISH", "Near Support (UP)"
        elif res and abs(res - px) <= 0.6 * atr and c[-1] < c[-2]:
            bias, zone = "BEARISH", "Near Resistance (DOWN)"
        elif res and c[-2] <= res and px > res:
            bias, zone = "BULLISH", "Resistance Breakout (UP)"
        elif sup and c[-2] >= sup and px < sup:
            bias, zone = "BEARISH", "Support Breakdown (DOWN)"
        txt = f"S: {sup or '—'} | R: {res or '—'} ({zone})"
        return {"support": sup, "resistance": res,
                "bias": bias, "zone": zone, "summary": txt}
