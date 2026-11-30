"""Support & Resistance detector (closed bars)."""
import numpy as np
import pandas as pd


def _cluster(vals, tol):
    zones = []
    for v in sorted(vals):
        if zones and abs(v - zones[-1][0]) <= tol:
            avg, cnt = zones[-1]
            zones[-1] = ((avg * cnt + v) / (cnt + 1), cnt + 1)
        else:
            zones.append((v, 1))
    return zones


def _retest(h, l, c, lvls, atr):
    if len(c) < 14:
        return None, None
    for lv in lvls:
        was_lo = np.min(c[-12:-3]) < lv - 0.1 * atr
        brk_up = np.max(c[-10:-1]) > lv + 0.1 * atr
        tch_up = l[-1] <= lv + 0.35 * atr and c[-1] > lv
        if was_lo and brk_up and tch_up and c[-1] >= c[-2]:
            return "BULLISH", "Breakout Retest (UP)"
        was_hi = np.max(c[-12:-3]) > lv + 0.1 * atr
        brk_dn = np.min(c[-10:-1]) < lv - 0.1 * atr
        tch_dn = h[-1] >= lv - 0.35 * atr and c[-1] < lv
        if was_hi and brk_dn and tch_dn and c[-1] <= c[-2]:
            return "BEARISH", "Breakdown Retest (DOWN)"
    return None, None


class SupportResistanceEngine:
    """Finds nearest Support & Resistance levels and bias."""

    def analyze(self, df: pd.DataFrame):
        if df is None or len(df) < 30:
            return {"support": None, "resistance": None,
                    "bias": "NEUTRAL", "zone": "No levels",
                    "summary": "—"}
        w = df.tail(120).reset_index(drop=True)
        h = w["High"].to_numpy(dtype=float)
        l = w["Low"].to_numpy(dtype=float)
        c = w["Close"].to_numpy(dtype=float)
        tr = np.maximum(h[1:] - l[1:], np.abs(h[1:] - c[:-1]))
        atr = max(float(np.mean(tr[-14:])), 0.1)
        hi, lo = [], []
        for i in range(3, len(h) - 3):
            if h[i] >= np.max(h[i - 3:i + 4]):
                hi.append(float(h[i]))
            if l[i] <= np.min(l[i - 3:i + 4]):
                lo.append(float(l[i]))
        rz, sz = _cluster(hi, 0.7 * atr), _cluster(lo, 0.7 * atr)
        px = float(c[-1])
        lo_z = [z for z in sz if z[0] <= px + 0.3 * atr]
        hi_z = [z for z in rz if z[0] >= px - 0.3 * atr]
        sup = round(max(lo_z)[0], 2) if lo_z else None
        res = round(min(hi_z)[0], 2) if hi_z else None
        lvls = [z[0] for z in rz + sz]
        rb, rz_t = _retest(h, l, c, lvls, atr)
        bias = rb or "NEUTRAL"
        zone = rz_t or "Mid-Range"
        if rb:
            pass
        elif sup and abs(px - sup) <= 0.6 * atr and c[-1] >= c[-2]:
            bias, zone = "BULLISH", "Near Support (UP)"
        elif res and abs(res - px) <= 0.6 * atr and c[-1] <= c[-2]:
            bias, zone = "BEARISH", "Near Resistance (DOWN)"
        elif res and c[-2] <= res and px > res:
            bias, zone = "BULLISH", "Resistance Breakout (UP)"
        elif sup and c[-2] >= sup and px < sup:
            bias, zone = "BEARISH", "Support Breakdown (DOWN)"
        txt = f"S: {sup or '—'} | R: {res or '—'} ({zone})"
        return {"support": sup, "resistance": res,
                "bias": bias, "zone": zone, "summary": txt}
