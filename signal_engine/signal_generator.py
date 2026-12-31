"""End-to-end XAUUSD M5 Signal-Generation Engine (analysis-only)."""
from data.validation.quality_validator import CandleQualityValidator
from data.validation.safety_gate import (
    FreshnessEngine, DataSafetyController)
from indicators.engine import TechnicalIndicatorEngine
from smc.mtf_engine import MultiTimeframeEngine
from ict.ict_engine import ICTEngine
from quantitative.quant_engine import QuantitativeEngine
from confluence.confluence_engine import ConfluenceEngine
from confluence.master_confluence import MasterConfluenceEngine
from risk_management.risk_engine import RiskManagementEngine
from chart_patterns import ChartPatternEngine
from sr_levels import SupportResistanceEngine
from volume_profile import VolumeProfileEngine
from volume_analyzer import VolumeAnalyzer

class GoldVisionSignalEngine:
    def __init__(self, min_candles=30):
        self.qv = CandleQualityValidator(min_candles=min_candles)
        self.fe, self.gate = FreshnessEngine(), DataSafetyController()
        self.ind = TechnicalIndicatorEngine()
        self.mtf = MultiTimeframeEngine()
        self.ict, self.quant = ICTEngine(), QuantitativeEngine()
        self.core_conf = ConfluenceEngine()
        self.master_conf = MasterConfluenceEngine()
        self.risk = RiskManagementEngine()
        self.pat = ChartPatternEngine()
        self.sr = SupportResistanceEngine()
        self.vp = VolumeProfileEngine()
        self.vol = VolumeAnalyzer()

    def generate(self, m5_df, m15_df=None, h1_df=None, ml_out=None,
                 reference_time=None, max_age_minutes=15,
                 instrument="XAUUSD"):
        q_rep = self.qv.inspect(m5_df, timeframe="M5")
        f_rep = self.fe.check(m5_df, max_age_minutes, reference_time)
        safe = self.gate.evaluate(q_rep, f_rep)
        if not safe["allow_analysis"]:
            return {
                "instrument": instrument, "timeframe": "M5",
                "execution_mode": "ANALYSIS_ONLY_NO_LIVE_ORDERS",
                "direction": "WAIT", "signal_state": "BLOCKED",
                "timestamp_utc": f_rep.get("latest_timestamp"),
                "reason": "DATA_SAFETY_BLOCKED",
                "risk": self.risk.evaluate("WAIT", None, None),
                "supporting_evidence": [],
                "conflicting_evidence": safe["reasons"],
                "ml_probability": None, "safety": safe}
        m5c = (m5_df[m5_df["complete"] == True].reset_index(drop=True)
               if "complete" in m5_df.columns
               else m5_df.reset_index(drop=True))
        mtf = self.mtf.analyze(m5_df, m15_df, h1_df)
        smc = mtf["m5_smc"]
        core_in = {
            "Structure": smc["structure_v2"],
            "Market Structure": smc["market_structure"],
            "Liquidity": smc["liquidity"],
            "FVG": smc["fvg"], "Order Block": smc["order_blocks"]}
        core_out = self.core_conf.analyze(core_in)
        ind_out = self.ind.analyze(m5c)
        ict_out = self.ict.analyze(m5c, smc)
        q_out = self.quant.analyze(m5c)
        pat_out = self.pat.analyze(m5c)
        sr_out = self.sr.analyze(m5c)
        vp_out = self.vp.analyze(m5c)
        vol_out = self.vol.analyze(m5c)
        mc = self.master_conf.evaluate(
            core_out, mtf=mtf, ict=ict_out, ind=ind_out, quant=q_out,
            ml=ml_out, safety=safe, timestamp_utc=mtf["as_of_utc"],
            patterns=pat_out, sr=sr_out, vol=vol_out, vp=vp_out)
        cl = float(m5c["Close"].iloc[-1])
        atr = float(ind_out["latest"].get("ATR_14") or 0.0)
        risk = self.risk.evaluate(
            mc["decision"], cl, ind_out["latest"].get("ATR_14"),
            q_out["volatility_regime"])
        ok = mc["decision"] == "WAIT" or risk["risk_approved"]
        fdir = mc["decision"] if ok else "WAIT"
        frsn = (mc["reason"] if fdir == mc["decision"]
                else "DOWNGRADED_BY_RISK_GATE")
        if fdir in ("BUY", "SELL") and atr > 0:
            e20 = float(m5c["Close"].ewm(
                span=20, adjust=False).mean().iloc[-1])
            if fdir == "BUY" and (cl - e20) > 3.8 * atr:
                fdir, frsn = "WAIT", "BLOCKED_EXTREME_SPIKE_TOP"
            elif fdir == "SELL" and (e20 - cl) > 3.8 * atr:
                fdir, frsn = "WAIT", "BLOCKED_EXTREME_SPIKE_BOTTOM"
            if fdir == "WAIT":
                risk = self.risk.evaluate("WAIT", None, None)
        en = risk.get("entry_reference")
        sl = risk.get("stop_loss_reference")
        if fdir in ("BUY", "SELL") and en and sl:
            d = abs(float(en) - float(sl))
            sg = 1.0 if fdir == "BUY" else -1.0
            sc = max(mc["bull_score"], mc["bear_score"])
            e = float(en)
            t1 = round(e + sg * 1.2 * d, 2)
            t2 = round(e + sg * 2.0 * d, 2)
            sup = sr_out.get("support")
            res = sr_out.get("resistance")
            if (fdir == "BUY" and res is not None
                    and (float(res) - e) < 0.65 * (t1 - e)):
                fdir, frsn = "WAIT", "BLOCKED_RES_TOO_CLOSE"
            elif (fdir == "SELL" and sup is not None
                    and (e - float(sup)) < 0.65 * (e - t1)):
                fdir, frsn = "WAIT", "BLOCKED_SUP_TOO_CLOSE"
            if fdir == "WAIT":
                risk = self.risk.evaluate("WAIT", None, None)
            else:
                tr = ("Strong" if sc >= 7.5 else
                      ("Good" if sc >= 6.5 else "Standard"))
                risk["tp1"], risk["tp2"] = t1, t2
                risk["tp_summary"] = f"{t1} / {t2} ({tr})"
        ml_p = (ml_out.get("calibrated_probability")
                if isinstance(ml_out, dict) else None)
        return {
            "instrument": instrument, "timeframe": "M5",
            "execution_mode": "ANALYSIS_ONLY_NO_LIVE_ORDERS",
            "direction": fdir, "signal_state": mtf["signal_state"],
            "timestamp_utc": mtf["as_of_utc"], "reason": frsn,
            "scores": {"bull": mc["bull_score"],
                       "bear": mc["bear_score"]},
            "risk": risk,
            "supporting_evidence": mc["supporting_evidence"],
            "conflicting_evidence": mc["conflicting_evidence"],
            "ml_probability": ml_p, "mtf_biases": mtf["biases"],
            "market_regime": q_out["market_regime"],
            "patterns": pat_out, "sr": sr_out, "volume": vol_out, "vol_profile": vp_out, "safety": safe}
