"""GOLD VISION — COMEX Futures + Candle Pressure Volume."""
import numpy as np, pandas as pd

def attach_futures_volume(raw5: pd.DataFrame) -> pd.DataFrame:
    out = raw5.copy()
    try:
        import yfinance as yf
        gc = yf.download(
            "GC=F", period="5d", interval="5m",
            progress=False, auto_adjust=False)
        if gc is None or gc.empty: return out
        if isinstance(gc.columns, pd.MultiIndex):
            gc.columns = gc.columns.get_level_values(0)
        gc = gc.reset_index()
        tc = "Datetime" if "Datetime" in gc.columns else "Date"
        vdf = pd.DataFrame({
            "timestamp": pd.to_datetime(gc[tc], utc=True),
            "gvol": pd.to_numeric(
                gc["Volume"], errors="coerce").fillna(0.0)
        }).drop_duplicates(subset=["timestamp"])
        m = out.merge(vdf, on="timestamp", how="left")
        m["gvol"] = m["gvol"].fillna(0.0)
        if (m["gvol"].tail(20) > 0).sum() >= 5:
            out["Volume"] = m["gvol"].to_numpy(float)
    except Exception:
        pass
    return out

class VolumeAnalyzer:
    def analyze(self, df: pd.DataFrame) -> dict:
        if df is None or len(df) < 22:
            return {"bias": "NEUTRAL", "ratio": 1.0,
                "buy_pct": 50, "sell_pct": 50,
                "weak_volume": False, "source": "None",
                "summary": "Not enough candles"}
        hi, lo = df["High"].astype(float), df["Low"].astype(float)
        op, cl = df["Open"].astype(float), df["Close"].astype(float)
        vol = df["Volume"].astype(float)
        real = (vol.tail(20) > 0).sum() >= 5
        src = "COMEX Gold Futures" if real else "Candle Pressure"
        rng = (hi - lo).clip(lower=1e-6)
        v = (vol.replace(0.0, np.nan).ffill().fillna(0.0) if real
             else (rng + (cl - op).abs()) * 100.0)
        sma = v.rolling(20, min_periods=10).mean()
        avg = float(sma.iloc[-1]) if pd.notna(sma.iloc[-1]) else 0.0
        rat = round(float(v.iloc[-1]) / avg, 2) if avg > 0 else 1.0
        b3 = ((cl.tail(3) - lo.tail(3)) / rng.tail(3)).clip(0, 1)
        w3 = v.tail(3).clip(lower=1e-6)
        bp = int(round(float((b3 * w3).sum() / w3.sum()) * 100))
        sp = 100 - bp
        tp = (hi + lo + cl) / 3.0
        vw = float((tp.tail(48) * v.tail(48)).sum() / max(
            float(v.tail(48).sum()), 1e-6))
        abv = float(cl.iloc[-1]) >= vw
        grn = float(cl.iloc[-1]) > float(op.iloc[-1])
        red = float(cl.iloc[-1]) < float(op.iloc[-1])
        wk = rat < 0.75
        bias = "NEUTRAL"
        if grn and ((rat >= 1.2 or bp >= 60) and abv
                    or (rat >= 1.5 and bp >= 62)):
            bias = "BULLISH"
        elif red and ((rat >= 1.2 or sp >= 60) and not abv
                      or (rat >= 1.5 and sp >= 62)):
            bias = "BEARISH"
        hi_v = rat >= 1.4
        lbl = ("Strong Buyers" if bias == "BULLISH" and hi_v
               else "Buyer Control" if bias == "BULLISH"
               else "Strong Sellers" if bias == "BEARISH" and hi_v
               else "Seller Control" if bias == "BEARISH"
               else "Weak Volume" if wk else "Balanced Volume")
        vp = "Above VWAP" if abv else "Below VWAP"
        lv = ("HIGH VOLUME" if rat >= 1.3 else
              "LOW VOLUME" if rat < 0.75 else
              "NORMAL VOLUME")
        vn = int(round(float(v.iloc[-1])))
        va = int(round(avg))
        return {
            "bias": bias, "ratio": rat, "buy_pct": bp,
            "sell_pct": sp, "vwap": round(vw, 2),
            "vwap_pos": vp, "weak_volume": wk, "source": src,
            "vol_now": vn, "vol_avg": va, "level": lv,
            "summary": f"{lv} | {vn:,} ({rat:.2f}x) | {lbl}"}
