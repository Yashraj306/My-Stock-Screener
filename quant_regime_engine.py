"""
Module 1: Market Regime Detection, Momentum & Mean-Reversion Engine
Compatible with NSE/BSE & F&O Quant Screener JSON Schema
"""

from __future__ import annotations
import math
from typing import Dict, List, Any, Optional


def _ema(values: List[float], period: int) -> List[float]:
    if not values or period <= 0:
        return []
    k = 2.0 / (period + 1.0)
    out = [float(values[0])]
    for price in values[1:]:
        out.append((float(price) * k) + (out[-1] * (1.0 - k)))
    return out


def _atr(highs: List[float], lows: List[float], closes: List[float], period: int = 14) -> float:
    n = min(len(highs), len(lows), len(closes))
    if n < 2:
        return 0.0
    trs: List[float] = []
    for i in range(1, n):
        tr = max(
            highs[i] - lows[i],
            abs(highs[i] - closes[i - 1]),
            abs(lows[i] - closes[i - 1]),
        )
        trs.append(tr)
    if not trs:
        return 0.0
    window = trs[-period:] if len(trs) >= period else trs
    return sum(window) / len(window)


def _rsi(closes: List[float], period: int = 14) -> float:
    if len(closes) <= period:
        return 50.0
    gains: List[float] = []
    losses: List[float] = []
    for i in range(1, len(closes)):
        diff = closes[i] - closes[i - 1]
        gains.append(max(diff, 0.0))
        losses.append(max(-diff, 0.0))
    avg_gain = sum(gains[-period:]) / period
    avg_loss = sum(losses[-period:]) / period
    if avg_loss == 0:
        return 100.0 if avg_gain > 0 else 50.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))


def _zscore(closes: List[float], period: int = 20) -> float:
    if len(closes) < period:
        return 0.0
    window = closes[-period:]
    mean = sum(window) / period
    variance = sum((x - mean) ** 2 for x in window) / period
    std = math.sqrt(variance)
    if std == 0:
        return 0.0
    return (closes[-1] - mean) / std


def analyze_stock_regime_and_signals(
    symbol: str,
    opens: List[float],
    highs: List[float],
    lows: List[float],
    closes: List[float],
    volumes: List[float],
    index_return_5d: float = 0.0,
) -> Dict[str, Any]:
    """
    Computes:
      1. market_regime: TREND_UP | TREND_DOWN | RANGE_BOUND | HIGH_VOLATILITY
      2. Momentum & Relative Strength metrics (EMA20, EMA50, RSI14, 5d RS, Vol Ratio)
      3. Mean-Reversion Z-Score & Overextension flags (to avoid chasing exhaustion)
      4. Adjusted Bullish / Bearish Signal Scores & Alignment Status
    """
    n = len(closes)
    if n < 20:
        return {
            "symbol": symbol,
            "market_regime": "RANGE_BOUND",
            "alignment_status": "MIXED",
            "atr": 0.0,
            "atr_pct": 0.0,
            "rsi_14": 50.0,
            "zscore_20": 0.0,
            "vol_ratio": 1.0,
            "rs_5d_vs_index": 0.0,
            "mean_reversion_alert": "NONE",
            "bull_algo_adj": 0,
            "bear_algo_adj": 0,
            "algo_notes": ["Insufficient history (<20 bars)"],
        }

    last_close = float(closes[-1])
    ema20_series = _ema(closes, 20)
    ema50_series = _ema(closes, min(50, n))
    ema20 = ema20_series[-1]
    ema50 = ema50_series[-1]

    atr14 = _atr(highs, lows, closes, 14)
    atr_pct = (atr14 / last_close * 100.0) if last_close > 0 else 0.0
    rsi14 = _rsi(closes, 14)
    z20 = _zscore(closes, 20)

    # Volume surge vs 20-day average
    vol_window = volumes[-21:-1] if len(volumes) >= 21 else volumes[:-1]
    avg_vol = (sum(vol_window) / len(vol_window)) if vol_window else 1.0
    vol_ratio = (volumes[-1] / avg_vol) if avg_vol > 0 else 1.0

    # 5-day Relative Strength vs Benchmark Index (e.g., NIFTY)
    ret_5d = ((last_close - closes[-6]) / closes[-6] * 100.0) if n >= 6 and closes[-6] > 0 else 0.0
    rs_5d = ret_5d - float(index_return_5d)

    # 1. Regime Classification
    if atr_pct >= 3.8 or abs(z20) >= 2.6:
        regime = "HIGH_VOLATILITY"
    elif last_close > ema20 > ema50 and rsi14 >= 55.0:
        regime = "TREND_UP"
    elif last_close < ema20 < ema50 and rsi14 <= 45.0:
        regime = "TREND_DOWN"
    else:
        regime = "RANGE_BOUND"

    # 2. Mean-Reversion / Exhaustion Check
    mr_alert = "NONE"
    if z20 >= 2.2 or rsi14 >= 76.0:
        mr_alert = "OVERBOUGHT_MR_RISK"
    elif z20 <= -2.2 or rsi14 <= 24.0:
        mr_alert = "OVERSOLD_MR_BOUNCE"

    # 3. Algo Score Adjustments & Notes
    bull_adj = 0
    bear_adj = 0
    notes: List[str] = []

    if regime == "TREND_UP":
        bull_adj += 12
        bear_adj -= 10
        notes.append(f"Regime TREND_UP (EMA20>{ema20:.2f}, RSI {rsi14:.1f})")
    elif regime == "TREND_DOWN":
        bear_adj += 12
        bull_adj -= 10
        notes.append(f"Regime TREND_DOWN (EMA20<{ema20:.2f}, RSI {rsi14:.1f})")
    elif regime == "HIGH_VOLATILITY":
        bull_adj -= 8
        bear_adj -= 8
        notes.append(f"High Volatility (ATR {atr_pct:.2f}%, Z {z20:.2f})")

    if vol_ratio >= 1.5:
        if last_close >= opens[-1]:
            bull_adj += 8
            notes.append(f"Bull Vol Surge {vol_ratio:.2f}x")
        else:
            bear_adj += 8
            notes.append(f"Bear Vol Surge {vol_ratio:.2f}x")

    if rs_5d >= 1.5:
        bull_adj += 7
        notes.append(f"5d RS +{rs_5d:.1f}%")
    elif rs_5d <= -1.5:
        bear_adj += 7
        notes.append(f"5d Weak RS {rs_5d:.1f}%")

    # Mean-Reversion Penalty / Counter-Setup Adjustment
    if mr_alert == "OVERBOUGHT_MR_RISK":
        bull_adj -= 12
        bear_adj += 6
        notes.append(f"MR Exhaustion Z={z20:.2f} (Avoid chasing longs)")
    elif mr_alert == "OVERSOLD_MR_BOUNCE":
        bear_adj -= 12
        bull_adj += 6
        notes.append(f"MR Oversold Z={z20:.2f} (Bounce risk on shorts)")

    # 4. Flow Alignment Status for UI Badge
    if (regime == "TREND_UP" and rs_5d > 0) or (regime == "TREND_DOWN" and rs_5d < 0):
        alignment = "ALIGNED"
    elif (regime == "TREND_UP" and rs_5d < -1.0) or (regime == "TREND_DOWN" and rs_5d > 1.0):
        alignment = "COUNTER_TREND"
    else:
        alignment = "MIXED"

    return {
        "symbol": symbol,
        "market_regime": regime,
        "alignment_status": alignment,
        "atr": round(atr14, 2),
        "atr_pct": round(atr_pct, 2),
        "ema_20": round(ema20, 2),
        "ema_50": round(ema50, 2),
        "rsi_14": round(rsi14, 2),
        "zscore_20": round(z20, 2),
        "vol_ratio": round(vol_ratio, 2),
        "rs_5d_vs_index": round(rs_5d, 2),
        "mean_reversion_alert": mr_alert,
        "bull_algo_adj": bull_adj,
        "bear_algo_adj": bear_adj,
        "algo_notes": notes,
    }
