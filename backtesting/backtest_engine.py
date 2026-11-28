"""Realistic, zero-look-ahead backtesting & out-of-sample engine."""

import numpy as np, pandas as pd


class BacktestEngine:
    def __init__(self, cost_per_side=0.30, max_hold_bars=24):
        if isinstance(cost_per_side, bool) or cost_per_side < 0:
            raise ValueError("cost_per_side must be >= 0")
        if isinstance(max_hold_bars, bool) or max_hold_bars < 1:
            raise ValueError("max_hold_bars must be >= 1")
        self.cost_per_side = float(cost_per_side)
        self.max_hold_bars = int(max_hold_bars)

    @staticmethod
    def _metrics(trades):
        if not trades:
            return {"trades": 0, "win_rate": 0.0, "total_pnl": 0.0,
                    "profit_factor": 0.0, "max_drawdown": 0.0}
        p = np.array([t["pnl"] for t in trades], dtype=float)
        w, l = p[p > 0].sum(), abs(p[p < 0].sum())
        pf = float(w / l) if l > 0 else (999.0 if w > 0 else 0.0)
        eq = np.cumsum(p)
        pk = np.maximum.accumulate(np.insert(eq, 0, 0.0))[1:]
        return {"trades": len(trades), "win_rate": round(float(np.mean(p > 0)), 4),
                "total_pnl": round(float(p.sum()), 4), "profit_factor": round(pf, 4),
                "max_drawdown": round(float(np.max(pk - eq)), 4)}

    def run(self, df: pd.DataFrame, signals: list, in_sample_ratio=0.70):
        if not isinstance(df, pd.DataFrame) or len(df) < 10:
            raise ValueError("df must have at least 10 bars")
        if not (0.5 <= in_sample_ratio <= 0.9):
            raise ValueError("in_sample_ratio must be in [0.5, 0.9]")
        w, split = df.reset_index(drop=True), int(len(df) * in_sample_ratio)
        is_tr, oos_tr = [], []
        for s in signals:
            i, d = int(s["bar_index"]), str(s["direction"]).upper()
            if d not in ("BUY", "SELL") or i + 1 >= len(w):
                continue
            eb, sl, tp = i + 1, float(s["sl"]), float(s["tp"])
            entry = float(w.loc[eb, "Open"])
            last_j = min(eb + self.max_hold_bars, len(w))
            ex_p, rsn = float(w.loc[last_j - 1, "Close"]), "TIME_EXIT"
            for j in range(eb, last_j):
                hi, lo = float(w.loc[j, "High"]), float(w.loc[j, "Low"])
                if d == "BUY":
                    if lo <= sl: ex_p, rsn = sl, "SL_HIT"; break
                    if hi >= tp: ex_p, rsn = tp, "TP_HIT"; break
                else:
                    if hi >= sl: ex_p, rsn = sl, "SL_HIT"; break
                    if lo <= tp: ex_p, rsn = tp, "TP_HIT"; break
            gross = (ex_p - entry) if d == "BUY" else (entry - ex_p)
            rec = {"bar_index": i, "direction": d, "pnl": round(gross - 2 * self.cost_per_side, 4), "reason": rsn}
            (is_tr if i < split else oos_tr).append(rec)
        return {"in_sample": self._metrics(is_tr), "out_of_sample": self._metrics(oos_tr),
                "split_index": split, "cost_per_side": self.cost_per_side,
                "past_backtest_not_proof_of_future_profit": True}
