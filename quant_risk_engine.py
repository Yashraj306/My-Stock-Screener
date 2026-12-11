"""
Module 2: Risk, Reward-to-Risk (R:R) & Position Sizing Engine
Evaluates setup risk, computes R:R ratio, flags low-R:R setups, and calculates position size.
"""

from __future__ import annotations
from typing import Dict, Any, Optional


def evaluate_trade_risk(
    symbol: str,
    side: str,
    entry: float,
    stop_loss: float,
    target_1: float,
    target_2: Optional[float] = None,
    capital: float = 100000.0,
    max_risk_pct: float = 1.0,
    min_rr_threshold: float = 1.2,
) -> Dict[str, Any]:
    """
    Computes risk per share/unit, reward per share/unit, R:R ratio,
    suggested position quantity (based on capital & risk %), and quality flag.
    """
    side_u = str(side or "").upper()
    entry_f = float(entry or 0.0)
    sl_f = float(stop_loss or 0.0)
    t1_f = float(target_1 or 0.0)
    t2_f = float(target_2) if target_2 is not None else t1_f

    if entry_f <= 0 or sl_f <= 0 or t1_f <= 0:
        return {
            "symbol": symbol,
            "risk_per_unit": 0.0,
            "reward_t1": 0.0,
            "reward_t2": 0.0,
            "rr_ratio": 0.0,
            "suggested_qty": 0,
            "max_loss_amount": 0.0,
            "risk_status": "INVALID_LEVELS",
            "is_acceptable_rr": False,
        }

    if side_u == "BULLISH":
        risk_per_unit = max(entry_f - sl_f, 0.0)
        reward_t1 = max(t1_f - entry_f, 0.0)
        reward_t2 = max(t2_f - entry_f, reward_t1)
    elif side_u == "BEARISH":
        risk_per_unit = max(sl_f - entry_f, 0.0)
        reward_t1 = max(entry_f - t1_f, 0.0)
        reward_t2 = max(entry_f - t2_f, reward_t1)
    else:
        risk_per_unit = abs(entry_f - sl_f)
        reward_t1 = abs(t1_f - entry_f)
        reward_t2 = max(abs(t2_f - entry_f), reward_t1)

    if risk_per_unit <= 0:
        rr_ratio = 0.0
        suggested_qty = 0
        max_loss_amount = 0.0
        risk_status = "ZERO_RISK_DIST"
    else:
        rr_ratio = reward_t1 / risk_per_unit
        max_loss_amount = (float(capital) * float(max_risk_pct)) / 100.0
        suggested_qty = int(max_loss_amount // risk_per_unit)

        if rr_ratio < 1.0:
            risk_status = "LOW_RR"
        elif rr_ratio < min_rr_threshold:
            risk_status = "MODERATE_RR"
        else:
            risk_status = "GOOD_RR"

    return {
        "symbol": symbol,
        "risk_per_unit": round(risk_per_unit, 2),
        "reward_t1": round(reward_t1, 2),
        "reward_t2": round(reward_t2, 2),
        "rr_ratio": round(rr_ratio, 2),
        "suggested_qty": max(suggested_qty, 0),
        "max_loss_amount": round(max_loss_amount, 2),
        "risk_status": risk_status,
        "is_acceptable_rr": rr_ratio >= min_rr_threshold,
    }
