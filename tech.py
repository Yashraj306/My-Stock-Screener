from typing import Any
import numpy as np
import pandas as pd


def clean_ohlcv(df: pd.DataFrame | None) -> pd.DataFrame | None:
    """
    Normalizes and validates OHLCV columns, sorts by date/index, and removes invalid rows.
    """
    if df is None or getattr(df, "empty", True):
        return None

    out = df.copy()
    col_map = {}
    for col in out.columns:
        low = str(col).strip().lower()
        if low in {"open", "high", "low", "close", "adj close", "volume", "date", "datetime"}:
            col_map[col] = low

    out = out.rename(columns=col_map)
    if "close" not in out.columns and "adj close" in out.columns:
        out["close"] = out["adj close"]

    required = ["open", "high", "low", "close"]
    if not all(c in out.columns for c in required):
        return None

    if "volume" not in out.columns:
        out["volume"] = 0.0

    if "date" in out.columns:
        dt_idx = pd.to_datetime(out["date"], errors="coerce")
        out = out.assign(_dt=dt_idx).dropna(subset=["_dt"]).sort_values("_dt")
        out = out.set_index("_dt")
    else:
        try:
            out.index = pd.to_datetime(out.index, errors="coerce")
            out = out[out.index.notna()].sort_index()
        except Exception:
            pass

    for c in ["open", "high", "low", "close", "volume"]:
        out[c] = pd.to_numeric(out[c], errors="coerce")

    out = out.dropna(subset=["open", "high", "low", "close"])
    out = out[(out["close"] > 0) & (out["high"] > 0) & (out["low"] > 0) & (out["open"] > 0)]
    out["volume"] = out["volume"].fillna(0.0).clip(lower=0.0)

    if out.empty:
        return None

    out = out.rename(columns={
        "open": "Open",
        "high": "High",
        "low": "Low",
        "close": "Close",
        "volume": "Volume",
    })
    return out[["Open", "High", "Low", "Close", "Volume"]]


def compute_indicators(df: pd.DataFrame | None) -> dict[str, Any] | None:
    """
    Computes core technical indicators (EMA20, EMA50, RSI14, ATR14, Volume Ratio)
    and baseline directional scores.
    """
    if df is None or getattr(df, "empty", True) or len(df) < 15:
        return None

    close_s = pd.to_numeric(df["Close"], errors="coerce").dropna()
    high_s = pd.to_numeric(df["High"], errors="coerce").dropna()
    low_s = pd.to_numeric(df["Low"], errors="coerce").dropna()
    vol_s = pd.to_numeric(df["Volume"], errors="coerce").fillna(0.0)

    if len(close_s) < 15 or len(high_s) < 15 or len(low_s) < 15:
        return None

    close_val = float(close_s.iloc[-1])
    prev_close = float(close_s.iloc[-2]) if len(close_s) >= 2 else close_val
    chg_pct = ((close_val - prev_close) / prev_close) * 100.0 if prev_close > 0 else 0.0

    ema20_s = close_s.ewm(span=20, adjust=False).mean()
    ema50_s = close_s.ewm(span=min(50, len(close_s)), adjust=False).mean()
    ema20 = float(ema20_s.iloc[-1])
    ema50 = float(ema50_s.iloc[-1])

    # Wilder's RSI (14)
    delta = close_s.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta.clip(upper=0.0))
    avg_gain = gain.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi_s = 100.0 - (100.0 / (1.0 + rs))
    rsi_val = float(rsi_s.iloc[-1]) if pd.notna(rsi_s.iloc[-1]) else 50.0
    if np.isnan(rsi_val):
        rsi_val = 50.0

    # Wilder's ATR (14)
    prev_c_s = close_s.shift(1)
    tr1 = high_s - low_s
    tr2 = (high_s - prev_c_s).abs()
    tr3 = (low_s - prev_c_s).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr_s = tr.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    atr_val = float(atr_s.iloc[-1]) if pd.notna(atr_s.iloc[-1]) else float(tr.tail(14).mean())
    if not atr_val or np.isnan(atr_val) or atr_val <= 0:
        atr_val = max(close_val * 0.015, 0.5)

    avg_vol_20 = float(vol_s.tail(20).mean()) if len(vol_s) >= 1 else 0.0
    last_vol = float(vol_s.iloc[-1]) if len(vol_s) >= 1 else 0.0
    vol_ratio = (last_vol / avg_vol_20) if avg_vol_20 > 0 else 1.0

    bull_score = 40.0
    if close_val > ema20:
        bull_score += 18.0
    if ema20 > ema50:
        bull_score += 14.0
    if 50.0 <= rsi_val <= 78.0:
        bull_score += 12.0
    if vol_ratio >= 1.2:
        bull_score += 10.0
    if chg_pct > 0:
        bull_score += 6.0

    bear_score = 40.0
    if close_val < ema20:
        bear_score += 18.0
    if ema20 < ema50:
        bear_score += 14.0
    if 22.0 <= rsi_val <= 50.0:
        bear_score += 12.0
    if vol_ratio >= 1.2:
        bear_score += 10.0
    if chg_pct < 0:
        bear_score += 6.0

    return {
        "close": round(close_val, 2),
        "change_pct": round(chg_pct, 2),
        "ema20": round(ema20, 2),
        "ema50": round(ema50, 2),
        "rsi": round(rsi_val, 1),
        "atr": round(atr_val, 2),
        "vol_ratio": round(vol_ratio, 2),
        "bull_score": round(min(100.0, bull_score), 2),
        "bear_score": round(min(100.0, bear_score), 2),
    }
