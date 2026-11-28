"""Time-series-safe, drift-monitored ML probability engine."""

import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

class TimeSeriesMLEngine:
    def __init__(self, min_samples=80, max_brier=0.25, drift_z=4.0):
        if min_samples < 40 or not (0 < max_brier <= 0.25) or drift_z <= 1:
            raise ValueError("Invalid ML thresholds")
        self.min_samples, self.max_brier = int(min_samples), float(max_brier)
        self.drift_z, self.model, self.is_validated = float(drift_z), None, False
        self.feature_cols, self.train_mean, self.train_std, self.metrics = [], None, None, {}

    @staticmethod
    def build_supervised(features, close, horizon=3):
        if horizon < 1: raise ValueError("horizon must be >= 1")
        y = (close.shift(-horizon) > close).astype(float)
        y.iloc[-horizon:] = np.nan
        ok = features.notna().all(axis=1) & y.notna()
        return features.loc[ok].copy(), y.loc[ok].astype(int)

    def _pipe(self):
        return Pipeline([("sc", StandardScaler()), ("clf", LogisticRegression(C=0.5, max_iter=500))])

    def fit_walk_forward(self, X, y, n_splits=4):
        self.is_validated = False
        if not isinstance(X, pd.DataFrame) or len(X) < self.min_samples:
            return {"validated": False, "reason": "INSUFFICIENT_SAMPLES"}
        if y.nunique() < 2:
            return {"validated": False, "reason": "SINGLE_CLASS_TARGET"}
        oof_p, oof_y = [], []
        for tr, te in TimeSeriesSplit(n_splits=n_splits).split(X):
            if y.iloc[tr].nunique() < 2: continue
            m = self._pipe().fit(X.iloc[tr], y.iloc[tr])
            oof_p.extend(m.predict_proba(X.iloc[te])[:, 1]); oof_y.extend(y.iloc[te])
        if not oof_y: return {"validated": False, "reason": "NO_VALID_FOLDS"}
        brier = float(brier_score_loss(oof_y, oof_p))
        acc = float(np.mean((np.array(oof_p) >= 0.5) == np.array(oof_y)))
        self.model = self._pipe().fit(X, y)
        self.feature_cols = list(X.columns)
        self.train_mean = X.mean(axis=0).to_numpy(float)
        sd = X.std(ddof=0).to_numpy(float)
        self.train_std = np.where(sd > 0, sd, 1.0)
        self.is_validated = bool(brier < self.max_brier)
        self.metrics = {"oos_brier": round(brier, 5), "oos_accuracy": round(acc, 4), "validated": self.is_validated}
        return dict(self.metrics)

    def predict_latest(self, row):
        if not self.is_validated or self.model is None:
            return {"ml_signal": "ABSTAIN", "calibrated_probability": None, "drift_detected": False}
        x = row[self.feature_cols].iloc[[-1]]
        v = x.to_numpy(float)[0]
        if not np.isfinite(v).all():
            return {"ml_signal": "ABSTAIN", "calibrated_probability": None, "drift_detected": True}
        z = float(np.max(np.abs((v - self.train_mean) / self.train_std)))
        if z > self.drift_z:
            return {"ml_signal": "ABSTAIN", "calibrated_probability": None, "drift_detected": True}
        p = float(self.model.predict_proba(x)[0, 1])
        sig = "BULLISH_BIAS" if p >= 0.58 else ("BEARISH_BIAS" if p <= 0.42 else "NEUTRAL")
        return {"ml_signal": sig, "calibrated_probability": round(p, 4), "drift_detected": False}
