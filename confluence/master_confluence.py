"""Master Multi-Layer Confluence Coordinator (default = WAIT)."""

WEIGHTS = {"CORE_SMC": 3.0, "MTF": 2.0, "ICT": 1.5,
           "INDICATORS": 1.0, "QUANT": 1.0, "ML": 1.0, "PATTERNS": 1.5, "SR": 1.5}


class MasterConfluenceEngine:
    def __init__(self, min_score=5.5, min_margin=2.5):
        if min_score <= 0 or min_margin <= 0:
            raise ValueError("Thresholds must be > 0")
        self.min_score, self.min_margin = float(min_score), float(min_margin)
        self.weights = dict(WEIGHTS)

    def evaluate(self, core_smc, mtf=None, ict=None, ind=None,
                 quant=None, ml=None, safety=None, timestamp_utc=None, patterns=None, sr=None):
        if not isinstance(core_smc, dict):
            raise ValueError("core_smc must be a dict")
        sup, conf, bull, bear = [], [], 0.0, 0.0

        def out(sig, rsn):
            return {"decision": sig, "reason": rsn, "timestamp_utc": timestamp_utc,
                    "bull_score": round(bull, 2), "bear_score": round(bear, 2),
                    "weights": dict(self.weights),
                    "supporting_evidence": sup, "conflicting_evidence": conf}

        if isinstance(safety, dict) and not safety.get("allow_analysis", False):
            conf.append("SAFETY_BLOCKED"); return out("WAIT", "DATA_SAFETY_BLOCKED")
        c_sig = str(core_smc.get("signal", "WAIT")).upper()
        c_rsn = str(core_smc.get("reason", "")).upper()
        if ("AMBIGU" in c_rsn and "UNAMBIGU" not in c_rsn) or "CONFLICT" in c_rsn:
            conf.append(f"CORE_SMC:{c_rsn}"); return out("WAIT", f"CORE_{c_rsn}")
        if c_sig == "BUY": bull += WEIGHTS["CORE_SMC"]; sup.append("CORE_SMC:BUY")
        elif c_sig == "SELL": bear += WEIGHTS["CORE_SMC"]; sup.append("CORE_SMC:SELL")

        if isinstance(mtf, dict):
            al = str(mtf.get("mtf_alignment", "NEUTRAL")).upper()
            if al == "CONFLICTING":
                conf.append("MTF:CONFLICTING"); return out("WAIT", "MTF_CONFLICTING")
            if al == "ALIGNED_BULLISH": bull += WEIGHTS["MTF"]; sup.append("MTF:BULL")
            elif al == "ALIGNED_BEARISH": bear += WEIGHTS["MTF"]; sup.append("MTF:BEAR")

        if isinstance(ict, dict):
            z, d = ict.get("zone"), ict.get("displacement")
            if z == "DISCOUNT" and d == "BULLISH_DISPLACEMENT":
                bull += WEIGHTS["ICT"]; sup.append("ICT:DISCOUNT_BULL")
            elif z == "PREMIUM" and d == "BEARISH_DISPLACEMENT":
                bear += WEIGHTS["ICT"]; sup.append("ICT:PREMIUM_BEAR")

        if isinstance(ind, dict):
            b = ind.get("bias")
            if b == "BULLISH_SUPPORT": bull += WEIGHTS["INDICATORS"]; sup.append("IND:BULL")
            elif b == "BEARISH_SUPPORT": bear += WEIGHTS["INDICATORS"]; sup.append("IND:BEAR")

        if isinstance(quant, dict):
            rg = quant.get("market_regime")
            if rg == "HIGH_VOLATILITY_CHOP":
                conf.append("QUANT:CHOP"); return out("WAIT", "HIGH_VOLATILITY_CHOP")
            if rg == "TRENDING_BULL": bull += WEIGHTS["QUANT"]; sup.append("QUANT:BULL")
            elif rg == "TRENDING_BEAR": bear += WEIGHTS["QUANT"]; sup.append("QUANT:BEAR")

        if isinstance(ml, dict) and not ml.get("drift_detected"):
            ms = ml.get("ml_signal")
            if ms == "BULLISH_BIAS": bull += WEIGHTS["ML"]; sup.append("ML:BULL")
            elif ms == "BEARISH_BIAS": bear += WEIGHTS["ML"]; sup.append("ML:BEAR")

        if isinstance(patterns, dict):
            pb = patterns.get('bias')
            if pb == 'BULLISH':
                bull += WEIGHTS['PATTERNS']
                sup.append('PATTERNS:BULL')
            elif pb == 'BEARISH':
                bear += WEIGHTS['PATTERNS']
                sup.append('PATTERNS:BEAR')
        if isinstance(sr, dict):
            sb = sr.get('bias')
            if sb == 'BULLISH':
                bull += WEIGHTS['SR']; sup.append('SR:SUPPORT')
            elif sb == 'BEARISH':
                bear += WEIGHTS['SR']; sup.append('SR:RESISTANCE')
        if bull > 0 and bear > 0:
            conf.append(f"OPPOSING:bull={bull},bear={bear}")
        if bull >= self.min_score and (bull - bear) >= self.min_margin:
            return out("BUY", "CONFLUENCE_BUY_CONFIRMED")
        if bear >= self.min_score and (bear - bull) >= self.min_margin:
            return out("SELL", "CONFLUENCE_SELL_CONFIRMED")
        return out("WAIT", "INSUFFICIENT_CONFLUENCE")
