"""End-to-end XAUUSD M5 Signal-Generation Engine (analysis-only)."""

from data.validation.quality_validator import CandleQualityValidator
from data.validation.safety_gate import FreshnessEngine, DataSafetyController
from indicators.engine import TechnicalIndicatorEngine
from smc.mtf_engine import MultiTimeframeEngine
from ict.ict_engine import ICTEngine
from quantitative.quant_engine import QuantitativeEngine
from confluence.confluence_engine import ConfluenceEngine
from confluence.master_confluence import MasterConfluenceEngine
from risk_management.risk_engine import RiskManagementEngine
from chart_patterns import ChartPatternEngine
from sr_levels import SupportResistanceEngine


class GoldVisionSignalEngine:
    def __init__(self, min_candles=30):
        self.qv = CandleQualityValidator(min_candles=min_candles)
        self.fe, self.gate = FreshnessEngine(), DataSafetyController()
        self.ind, self.mtf = TechnicalIndicatorEngine(), MultiTimeframeEngine()
        self.ict, self.quant = ICTEngine(), QuantitativeEngine()
        self.core_conf = ConfluenceEngine()
        self.master_conf = MasterConfluenceEngine()
        self.risk = RiskManagementEngine()
        self.pat = ChartPatternEngine()
        self.sr = SupportResistanceEngine()

    def generate(self, m5_df, m15_df=None, h1_df=None, ml_out=None,
                 reference_time=None, max_age_minutes=15, instrument="XAUUSD"):
        q_rep = self.qv.inspect(m5_df, timeframe="M5")
        f_rep = self.fe.check(m5_df, max_age_minutes, reference_time)
        safe = self.gate.evaluate(q_rep, f_rep)
        if not safe["allow_analysis"]:
            en = risk.get("entry_reference")
            sl = risk.get("stop_loss_reference")
            if fdir in ("BUY", "SELL") and en and sl:
                d = abs(float(en) - float(sl))
                sg = 1.0 if fdir == "BUY" else -1.0
                sc = max(mc["bull_score"], mc["bear_score"])
                t1 = round(float(en) + sg * 1.2 * d, 2)
                t2 = round(float(en) + sg * 2.0 * d, 2)
                t3 = round(float(en) + sg * 3.0 * d, 2)
                tr = ("Strong" if sc >= 7.5 else
                      ("Good" if sc >= 6.0 else "Standard"))
                risk["tp1"], risk["tp2"], risk["tp3"] = t1, t2, t3
                risk["tp_summary"] = f"{t1} / {t2} / {t3} ({tr})"
            return {"instrument": instrument, "timeframe": "M5",
                    "execution_mode": "ANALYSIS_ONLY_NO_LIVE_ORDERS",
                    "direction": "WAIT", "signal_state": "BLOCKED",
                    "timestamp_utc": f_rep.get("latest_timestamp"),
                    "reason": "DATA_SAFETY_BLOCKED",
                    "risk": self.risk.evaluate("WAIT", None, None),
                    "supporting_evidence": [], "conflicting_evidence": safe["reasons"],
                    "ml_probability": None, "safety": safe}
        m5c = (m5_df[m5_df["complete"] == True].reset_index(drop=True)
               if "complete" in m5_df.columns else m5_df.reset_index(drop=True))
        mtf = self.mtf.analyze(m5_df, m15_df, h1_df)
        smc = mtf["m5_smc"]
        core_in = {"Structure": smc["structure_v2"], "Market Structure": smc["market_structure"],
                   "Liquidity": smc["liquidity"], "FVG": smc["fvg"], "Order Block": smc["order_blocks"]}
        core_out = self.core_conf.analyze(core_in)
        ind_out, ict_out = self.ind.analyze(m5c), self.ict.analyze(m5c, smc)
        q_out = self.quant.analyze(m5c)
        pat_out = self.pat.analyze(m5c)
        sr_out = self.sr.analyze(m5c)
        mc = self.master_conf.evaluate(core_out, mtf=mtf, ict=ict_out, ind=ind_out,
                                       quant=q_out, ml=ml_out, safety=safe,
                                       timestamp_utc=mtf["as_of_utc"], patterns=pat_out, sr=sr_out)
        risk = self.risk.evaluate(mc["decision"], float(m5c["Close"].iloc[-1]),
                                  ind_out["latest"].get("ATR_14"), q_out["volatility_regime"])
        fdir = mc["decision"] if (mc["decision"] == "WAIT" or risk["risk_approved"]) else "WAIT"
        frsn = mc["reason"] if fdir == mc["decision"] else "DOWNGRADED_BY_RISK_GATE"
        if fdir in ("BUY", "SELL"):
            cl = float(m5c["Close"].iloc[-1])
            e20 = float(m5c["Close"].ewm(span=20, adjust=False).mean().iloc[-1])
            atr = float(ind_out["latest"].get("ATR_14") or 0.0)
            hi48 = float(m5c["High"].tail(48).max())
            lo48 = float(m5c["Low"].tail(48).min())
            pos = (cl - lo48) / max(hi48 - lo48, 1e-6)
            if fdir == "BUY" and (pos > 0.85 or (atr > 0 and (cl - e20) > 1.5 * atr)):
                fdir, frsn = "WAIT", "BLOCKED_OVEREXTENDED_TOP"
            elif fdir == "SELL" and (pos < 0.15 or (atr > 0 and (e20 - cl) > 1.5 * atr)):
                fdir, frsn = "WAIT", "BLOCKED_OVEREXTENDED_BOTTOM"
        return {"instrument": instrument, "timeframe": "M5",
                "execution_mode": "ANALYSIS_ONLY_NO_LIVE_ORDERS",
                "direction": fdir, "signal_state": mtf["signal_state"],
                "timestamp_utc": mtf["as_of_utc"], "reason": frsn,
                "scores": {"bull": mc["bull_score"], "bear": mc["bear_score"]},
                "risk": risk, "supporting_evidence": mc["supporting_evidence"],
                "conflicting_evidence": mc["conflicting_evidence"],
                "ml_probability": ml_out.get("calibrated_probability") if isinstance(ml_out, dict) else None,
                "mtf_biases": mtf["biases"], "market_regime": q_out["market_regime"], "patterns": pat_out, "sr": sr_out, "safety": safe}
