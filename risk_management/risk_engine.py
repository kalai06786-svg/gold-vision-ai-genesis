"""Analytical risk-management engine (manual decision support only)."""

import math


class RiskManagementEngine:
    def __init__(self, sl_atr_mult=1.5, tp_atr_mult=3.0, min_rr=1.8):
        for v in (sl_atr_mult, tp_atr_mult, min_rr):
            if isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0:
                raise ValueError("Risk parameters must be > 0")
        self.sl_atr_mult = float(sl_atr_mult)
        self.tp_atr_mult = float(tp_atr_mult)
        self.min_rr = float(min_rr)

    def evaluate(self, decision, entry_price, atr_14, vol_regime="NORMAL_VOL"):
        dec = str(decision).strip().upper()
        if dec not in ("BUY", "SELL", "WAIT"):
            raise ValueError(f"Unsupported decision: {decision}")
        res = {
            "execution_mode": "ANALYSIS_ONLY_NO_LIVE_ORDERS",
            "decision": dec, "risk_approved": False,
            "entry_reference": None, "stop_loss_reference": None,
            "take_profit_reference": None, "risk_reward_ratio": None,
            "volatility_context": {"atr_14": atr_14, "regime": vol_regime},
            "invalidation_condition": "NO_ACTIVE_SETUP", "avoid_conditions": [],
        }
        if dec == "WAIT":
            res["avoid_conditions"].append("SIGNAL_IS_WAIT")
            return res
        avoid = []
        if entry_price is None or not math.isfinite(float(entry_price)) or float(entry_price) <= 0:
            avoid.append("INVALID_ENTRY_PRICE")
        if atr_14 is None or not math.isfinite(float(atr_14)) or float(atr_14) <= 0:
            avoid.append("MISSING_OR_INVALID_ATR")
        if str(vol_regime).upper() == "HIGH_VOLATILITY_CHOP":
            avoid.append("HIGH_VOLATILITY_CHOP")
        if avoid:
            res["avoid_conditions"] = avoid
            return res
        entry, atr = float(entry_price), float(atr_14)
        rd, wd = atr * self.sl_atr_mult, atr * self.tp_atr_mult
        rr = wd / rd
        if rr < self.min_rr:
            res["avoid_conditions"].append(f"RR_BELOW_MIN:{rr:.2f}")
            return res
        sl, tp = ((entry - rd, entry + wd) if dec == "BUY"
                  else (entry + rd, entry - wd))
        if sl <= 0 or tp <= 0:
            res["avoid_conditions"].append("NON_POSITIVE_LEVELS")
            return res
        res.update({
            "risk_approved": True, "entry_reference": round(entry, 4),
            "stop_loss_reference": round(sl, 4),
            "take_profit_reference": round(tp, 4),
            "risk_reward_ratio": round(rr, 2),
            "invalidation_condition": f"Close {'below' if dec=='BUY' else 'above'} {sl:.2f}",
        })
        return res
