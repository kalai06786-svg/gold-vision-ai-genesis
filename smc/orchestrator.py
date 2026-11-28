"""Unified SMC Orchestrator wrapping the 7 verified smc_ict/ engines."""

import sys
from pathlib import Path
import numpy as np
import pandas as pd

_SMC = str(Path(__file__).resolve().parents[1] / "smc_ict")
if _SMC not in sys.path:
    sys.path.insert(0, _SMC)

from market_structure import MarketStructureEngine
from structure_engine_v2 import StructureEngineV2
from structure_classifier import StructureClassifier
from structure_classifier_pipeline import combined_structure_classifier
from liquidity_engine import LiquidityDetectionEngine
from fvg_engine import FairValueGapEngine
from order_block_engine import OrderBlockEngine


class SMCOrchestrator:
    """Runs all 7 verified smc_ict/ engines and classifies state."""

    def __init__(self):
        self.ms = MarketStructureEngine()
        self.sv2 = StructureEngineV2()
        self.clf = StructureClassifier()
        self.liq = LiquidityDetectionEngine()
        self.fvg = FairValueGapEngine()
        self.ob = OrderBlockEngine()

    @staticmethod
    def _classify_condition(df, pipe_res):
        if int(pipe_res.get("ambiguous_count", 0)) > 0:
            return "AMBIGUOUS"
        d = str(pipe_res.get("final_direction", "NEUTRAL")).upper()
        rng = df["High"].astype(float) - df["Low"].astype(float)
        if len(rng) >= 20:
            r5, r20 = float(rng.tail(5).mean()), float(rng.tail(20).mean())
            if r20 > 0 and r5 >= r20 * 1.6:
                return "EXPANSION"
            if r20 > 0 and r5 <= r20 * 0.5:
                return "COMPRESSION"
        if int(pipe_res.get("choch_count", 0)) > 0 and d == "NEUTRAL":
            return "TRANSITION"
        return d if d in ("BULLISH", "BEARISH") else "RANGE"

    def analyze(self, df: pd.DataFrame):
        if not isinstance(df, pd.DataFrame) or df.empty:
            raise ValueError("Input must be a non-empty DataFrame")
        for c in ("Open", "High", "Low", "Close"):
            if c not in df.columns:
                raise ValueError(f"Missing column: {c}")
            if not np.isfinite(pd.to_numeric(df[c], errors="coerce")).all():
                raise ValueError(f"Invalid value in '{c}'")
        w = df.copy().reset_index(drop=True)
        sv2 = self.sv2.analyze(w)
        ev = sv2.get("break_events", [])
        pipe = combined_structure_classifier(ev)
        return {
            "status": "SMC_COMPLETE",
            "market_condition": self._classify_condition(w, pipe),
            "market_structure": self.ms.analyze(w), "structure_v2": sv2,
            "structure_classification": self.clf.classify(ev),
            "structure_pipeline": pipe, "liquidity": self.liq.analyze(w),
            "fvg": self.fvg.analyze(w), "order_blocks": self.ob.analyze(w),
        }
