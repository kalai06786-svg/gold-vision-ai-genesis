"""Major chart pattern detector (12 patterns, closed bars)."""
import numpy as np
import pandas as pd


def _swings(h, l, w=3):
    hi, lo = [], []
    for i in range(w, len(h) - w):
        hs, ls = h[i - w:i + w + 1], l[i - w:i + w + 1]
        if h[i] >= np.max(hs) and h[i] > np.min(hs):
            if not hi or i - hi[-1][0] >= w:
                hi.append((i, float(h[i])))
        if l[i] <= np.min(ls) and l[i] < np.max(ls):
            if not lo or i - lo[-1][0] >= w:
                lo.append((i, float(l[i])))
    return hi, lo


def _slope(pts):
    if len(pts) < 2:
        return 0.0
    xs = np.array([p[0] for p in pts], dtype=float)
    ys = np.array([p[1] for p in pts], dtype=float)
    return float(np.polyfit(xs, ys, 1)[0])


def _near(a, b, tol):
    return abs(a - b) <= tol


def _flag_pennant(c, h, l, atr):
    out = []
    if len(c) < 25:
        return out
    pole = c[-12] - c[-24]
    rng = float(np.max(h[-12:]) - np.min(l[-12:]))
    if abs(pole) < 2.2 * atr or rng <= 0 or rng > 0.65 * abs(pole):
        return out
    sh = float(np.polyfit(np.arange(12), h[-12:], 1)[0])
    sl = float(np.polyfit(np.arange(12), l[-12:], 1)[0])
    cv = sh < 0 and sl > 0
    if pole > 0 and c[-1] >= np.max(h[-12:-1]) - 0.15 * atr:
        out.append(("Bull Pennant" if cv else "Bull Flag", "BULLISH"))
    elif pole < 0 and c[-1] <= np.min(l[-12:-1]) + 0.15 * atr:
        out.append(("Bear Pennant" if cv else "Bear Flag", "BEARISH"))
    return out


def _tops_bottoms(hi, lo, c, atr):
    out, tol = [], 0.6 * atr
    if len(hi) >= 3:
        p1, p2, p3 = hi[-3], hi[-2], hi[-1]
        if _near(p1[1], p2[1], tol) and _near(p2[1], p3[1], tol):
            if c[-1] < p3[1] - 0.5 * atr:
                out.append(("Triple Top", "BEARISH"))
        elif (p2[1] > p1[1] + 0.4 * atr and p2[1] > p3[1] + 0.4 * atr
              and _near(p1[1], p3[1], tol)
              and c[-1] < p3[1] - 0.5 * atr):
            out.append(("Head & Shoulders", "BEARISH"))
    if len(hi) >= 2 and not any("Top" in x[0] for x in out):
        p1, p2 = hi[-2], hi[-1]
        if (p2[0] - p1[0] >= 4 and _near(p1[1], p2[1], tol)
                and c[-1] < p2[1] - 0.5 * atr):
            out.append(("Double Top", "BEARISH"))
    if len(lo) >= 3:
        t1, t2, t3 = lo[-3], lo[-2], lo[-1]
        if _near(t1[1], t2[1], tol) and _near(t2[1], t3[1], tol):
            if c[-1] > t3[1] + 0.5 * atr:
                out.append(("Triple Bottom", "BULLISH"))
        elif (t2[1] < t1[1] - 0.4 * atr and t2[1] < t3[1] - 0.4 * atr
              and _near(t1[1], t3[1], tol)
              and c[-1] > t3[1] + 0.5 * atr):
            out.append(("Inv. Head & Shoulders", "BULLISH"))
    if len(lo) >= 2 and not any("Bottom" in x[0] for x in out):
        t1, t2 = lo[-2], lo[-1]
        if (t2[0] - t1[0] >= 4 and _near(t1[1], t2[1], tol)
                and c[-1] > t2[1] + 0.5 * atr):
            out.append(("Double Bottom", "BULLISH"))
    return out


def _tri_wedge_box(hi, lo, c, atr):
    out = []
    if len(hi) < 2 or len(lo) < 2:
        return out
    sh, sl, fl = _slope(hi[-3:]), _slope(lo[-3:]), 0.03 * atr
    if abs(sh) <= fl and abs(sl) <= fl:
        if c[-1] > max(p[1] for p in hi[-3:]):
            out.append(("Rectangle Breakout", "BULLISH"))
        elif c[-1] < min(p[1] for p in lo[-3:]):
            out.append(("Rectangle Breakout", "BEARISH"))
    elif abs(sh) <= fl and sl > fl:
        if c[-1] > max(x[1] for x in hi[-3:]):
            out.append(("Ascending Triangle", "BULLISH"))
    elif sh < -fl and abs(sl) <= fl:
        if c[-1] < min(x[1] for x in lo[-3:]):
            out.append(("Descending Triangle", "BEARISH"))
    elif sh < -fl and sl > fl:
        if c[-1] > max(x[1] for x in hi[-3:]):
            out.append(("Symmetrical Triangle", "BULLISH"))
        elif c[-1] < min(x[1] for x in lo[-3:]):
            out.append(("Symmetrical Triangle", "BEARISH"))
    elif sh > fl and sl > fl and sl > sh * 1.15:
        if c[-1] < lo[-1][1]:
            out.append(("Rising Wedge", "BEARISH"))
    elif sh < -fl and sl < -fl and sh < sl * 1.15:
        if c[-1] > hi[-1][1]:
            out.append(("Falling Wedge", "BULLISH"))
    return out


def _cup_handle(c, atr):
    out = []
    if len(c) < 45:
        return out
    s = c[-45:]
    l_s, m_s, r_s, hd = s[:10], s[12:28], s[28:38], s[38:]
    lh, ml, rh = np.max(l_s), np.min(m_s), np.max(r_s)
    d = min(lh, rh) - ml
    if (_near(lh, rh, 0.8 * atr) and d >= 2.0 * atr
            and np.min(hd) > ml + 0.5 * d
            and s[-1] >= rh - 0.3 * atr):
        out.append(("Cup & Handle", "BULLISH"))
    ll, mh, rl = np.min(l_s), np.max(m_s), np.min(r_s)
    id_ = mh - max(ll, rl)
    if (_near(ll, rl, 0.8 * atr) and id_ >= 2.0 * atr
            and np.max(hd) < mh - 0.5 * id_
            and s[-1] <= rl + 0.3 * atr):
        out.append(("Inv. Cup & Handle", "BEARISH"))
    return out


def _candles(o, h, l, c, atr):
    out = []
    if len(c) < 3:
        return out
    o1, c1 = o[-2], c[-2]
    o2, h2, l2, c2 = o[-1], h[-1], l[-1], c[-1]
    body = abs(c2 - o2)
    up_w, lo_w = h2 - max(o2, c2), min(o2, c2) - l2
    if (c1 < o1 and c2 > o2 and o2 <= c1 and c2 >= o1
            and body >= 0.3 * atr):
        out.append(("Bullish Engulfing", "BULLISH"))
    elif (c1 > o1 and c2 < o2 and o2 >= c1 and c2 <= o1
            and body >= 0.3 * atr):
        out.append(("Bearish Engulfing", "BEARISH"))
    ref = max(body, 0.05 * atr)
    if lo_w >= 2.0 * ref and lo_w >= 0.4 * atr and up_w <= 0.3 * lo_w:
        out.append(("Hammer", "BULLISH"))
    elif up_w >= 2.0 * ref and up_w >= 0.4 * atr and lo_w <= 0.3 * up_w:
        out.append(("Shooting Star", "BEARISH"))
    return out


class ChartPatternEngine:
    """Detects 12 major chart patterns on closed candles."""

    def analyze(self, df: pd.DataFrame):
        if df is None or len(df) < 30:
            return {"patterns": [], "bias": "NEUTRAL",
                    "summary": "None detected"}
        found = []
        for k in range(2):
            sub = df if k == 0 else df.iloc[:-k]
            if len(sub) < 30: break
            w = sub.tail(80).reset_index(drop=True)
            o = w["Open"].to_numpy(dtype=float)
            h = w["High"].to_numpy(dtype=float)
            l = w["Low"].to_numpy(dtype=float)
            c = w["Close"].to_numpy(dtype=float)
            tr = np.maximum(h[1:] - l[1:], np.abs(h[1:] - c[:-1]))
            atr = max(float(np.mean(tr[-14:])), 0.1)
            hi, lo = _swings(h, l, w=3)
            found = (_flag_pennant(c, h, l, atr)
                     + _tops_bottoms(hi, lo, c, atr)
                     + _tri_wedge_box(hi, lo, c, atr)
                     + _cup_handle(c, atr)
                     + _candles(o, h, l, c, atr))
            if found: break
        b = sum(1 for _, d in found if d == "BULLISH")
        s = sum(1 for _, d in found if d == "BEARISH")
        bias = ("BULLISH" if b > s
                else ("BEARISH" if s > b else "NEUTRAL"))
        lbls = [f"{n} ({'UP' if d == 'BULLISH' else 'DOWN'})"
                for n, d in found]
        txt = ", ".join(lbls) if lbls else "None detected"
        return {"patterns": [n for n, _ in found],
                "bias": bias, "summary": txt}
