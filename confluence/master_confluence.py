"""Master Multi-Layer Confluence Coordinator (default = WAIT)."""

WEIGHTS = {"CORE_SMC": 3.0, "MTF": 2.0, "ICT": 1.5,
           "INDICATORS": 1.0, "QUANT": 1.0, "ML": 1.0, "PATTERNS": 1.5, "SR": 1.5, "VOLUME": 1.5, "VOL_PROFILE": 1.5}


class MasterConfluenceEngine:
    def __init__(self, min_score=5.0, min_margin=2.0):
        if min_score <= 0 or min_margin <= 0:
            raise ValueError("Thresholds must be > 0")
        self.min_score, self.min_margin = float(min_score), float(min_margin)
        self.weights = dict(WEIGHTS)

    def evaluate(self, core_smc, mtf=None, ict=None, ind=None,
                 quant=None, ml=None, safety=None, timestamp_utc=None, patterns=None, sr=None, vol=None, vp=None):
        if not isinstance(core_smc, dict):
            raise ValueError("core_smc must be a dict")
        bull_ev, bear_ev, conf, bull, bear = [], [], [], 0.0, 0.0

        def out(sig, rsn):
            if sig == "BUY":
                sup_out, conf_out = list(bull_ev), list(bear_ev) + list(conf)
            elif sig == "SELL":
                sup_out, conf_out = list(bear_ev), list(bull_ev) + list(conf)
            else:
                sup_out, conf_out = list(bull_ev) + list(bear_ev), list(conf)
            return {"decision": sig, "reason": rsn, "timestamp_utc": timestamp_utc,
                    "bull_score": round(bull, 2), "bear_score": round(bear, 2),
                    "weights": dict(self.weights),
                    "supporting_evidence": sup_out, "conflicting_evidence": conf_out}

        if isinstance(safety, dict) and not safety.get("allow_analysis", False):
            conf.append("SAFETY_BLOCKED"); return out("WAIT", "DATA_SAFETY_BLOCKED")
        c_sig = str(core_smc.get("signal", "WAIT")).upper()
        c_rsn = str(core_smc.get("reason", "")).upper()
        if ("AMBIGU" in c_rsn and "UNAMBIGU" not in c_rsn) or "CONFLICT" in c_rsn:
            conf.append(f"CORE_SMC:{c_rsn}"); return out("WAIT", f"CORE_{c_rsn}")
        if c_sig == "BUY": bull += self.weights["CORE_SMC"]; bull_ev.append("CORE_SMC:BUY")
        elif c_sig == "SELL": bear += self.weights["CORE_SMC"]; bear_ev.append("CORE_SMC:SELL")

        h1_b = str((mtf or {}).get("biases", {}).get("H1", "NEUTRAL")).upper()
        if isinstance(mtf, dict):
            al = str(mtf.get("mtf_alignment", "NEUTRAL")).upper()
            if al == "CONFLICTING":
                conf.append("MTF:CONFLICTING"); return out("WAIT", "MTF_CONFLICTING")
            if al == "ALIGNED_BULLISH": bull += self.weights["MTF"]; bull_ev.append("MTF:BULL")
            elif al == "ALIGNED_BEARISH": bear += self.weights["MTF"]; bear_ev.append("MTF:BEAR")

        if isinstance(ict, dict):
            z, d = ict.get("zone"), ict.get("displacement")
            if z == "DISCOUNT" and d == "BULLISH_DISPLACEMENT":
                bull += self.weights["ICT"]; bull_ev.append("ICT:DISCOUNT_BULL")
            elif z == "PREMIUM" and d == "BEARISH_DISPLACEMENT":
                bear += self.weights["ICT"]; bear_ev.append("ICT:PREMIUM_BEAR")

        if isinstance(ind, dict):
            b = ind.get("bias")
            if b == "BULLISH_SUPPORT": bull += self.weights["INDICATORS"]; bull_ev.append("IND:BULL")
            elif b == "BEARISH_SUPPORT": bear += self.weights["INDICATORS"]; bear_ev.append("IND:BEAR")

        if isinstance(quant, dict):
            rg = quant.get("market_regime")
            if rg == "HIGH_VOLATILITY_CHOP":
                conf.append("QUANT:CHOP"); return out("WAIT", "HIGH_VOLATILITY_CHOP")
            if rg == "TRENDING_BULL": bull += self.weights["QUANT"]; bull_ev.append("QUANT:BULL")
            elif rg == "TRENDING_BEAR": bear += self.weights["QUANT"]; bear_ev.append("QUANT:BEAR")

        if isinstance(ml, dict) and not ml.get("drift_detected"):
            ms = ml.get("ml_signal")
            if ms == "BULLISH_BIAS": bull += self.weights["ML"]; bull_ev.append("ML:BULL")
            elif ms == "BEARISH_BIAS": bear += self.weights["ML"]; bear_ev.append("ML:BEAR")

        if isinstance(patterns, dict):
            pb = patterns.get("bias")
            if pb == "BULLISH": bull += self.weights["PATTERNS"]; bull_ev.append("PATTERNS:BULL")
            elif pb == "BEARISH": bear += self.weights["PATTERNS"]; bear_ev.append("PATTERNS:BEAR")

        if isinstance(sr, dict):
            sb = sr.get("bias")
            if sb == "BULLISH": bull += self.weights["SR"]; bull_ev.append("SR:SUPPORT")
            elif sb == "BEARISH": bear += self.weights["SR"]; bear_ev.append("SR:RESISTANCE")

        if isinstance(vol, dict):
            vb = vol.get("bias")
            if vb == "BULLISH":
                bull += self.weights["VOLUME"]
                bull_ev.append("VOLUME:BULL")
            elif vb == "BEARISH":
                bear += self.weights["VOLUME"]
                bear_ev.append("VOLUME:BEAR")
            if vol.get("weak_volume"):
                conf.append("VOLUME:WEAK")
        if isinstance(vp, dict):
            vpb = vp.get("bias")
            if vpb == "BULLISH":
                bull += self.weights["VOL_PROFILE"]
                bull_ev.append("VP:BULL")
            elif vpb == "BEARISH":
                bear += self.weights["VOL_PROFILE"]
                bear_ev.append("VP:BEAR")
        if bull > 0 and bear > 0:
            conf.append(f"OPPOSING:bull={round(bull, 2)},bear={round(bear, 2)}")
        if h1_b == "BEARISH" and bull > bear:
            bull = max(0.0, bull - 1.0)
            conf.append("H1_CAUTION:BEARISH(-1.0)")
        elif h1_b == "BULLISH" and bear > bull:
            bear = max(0.0, bear - 1.0)
            conf.append("H1_CAUTION:BULLISH(-1.0)")
        if bull >= self.min_score and (bull - bear) >= self.min_margin:
            return out("BUY", "CONFLUENCE_BUY_CONFIRMED")
        if bear >= self.min_score and (bear - bull) >= self.min_margin:
            return out("SELL", "CONFLUENCE_SELL_CONFIRMED")
        return out("WAIT", "INSUFFICIENT_CONFLUENCE")
