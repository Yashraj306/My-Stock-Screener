"""
Module 3: Option Chain / OI Buildup & Execution Metrics Engine
Computes OI buildup signals, PCR context, OI target reference, and execution slice metrics.
"""

from __future__ import annotations
from typing import Dict, Any, Optional


def analyze_oi_and_execution(
    symbol: str,
    spot_price: float,
    side: str,
    total_call_oi: float = 0.0,
    total_put_oi: float = 0.0,
    call_oi_change: float = 0.0,
    put_oi_change: float = 0.0,
    price_change_pct: float = 0.0,
    oi_wall_strike: Optional[float] = None,
    order_qty: int = 100,
    avg_daily_vol: float = 1_000_000.0,
    spread_pct: float = 0.08,
    duration_minutes: int = 60,
) -> Dict[str, Any]:
    """
    Analyzes Option Chain / OI structure and computes practical execution metrics
    (TWAP interval/slice, POV participation %, and estimated slippage).
    """
    spot = float(spot_price or 0.0)
    side_u = str(side or "").upper()
    call_oi = float(total_call_oi or 0.0)
    put_oi = float(total_put_oi or 0.0)
    d_call = float(call_oi_change or 0.0)
    d_put = float(put_oi_change or 0.0)
    p_chg = float(price_change_pct or 0.0)

    # 1. Put-Call Ratio (PCR)
    if call_oi > 0:
        pcr = round(put_oi / call_oi, 2)
    else:
        pcr = 1.0

    # 2. OI Buildup Classification
    net_oi_chg = d_call + d_put
    if abs(net_oi_chg) <= 0 and abs(p_chg) < 0.15:
        oi_buildup = "NEUTRAL_OI"
    elif p_chg > 0.15 and net_oi_chg > 0:
        oi_buildup = "LONG_BUILDUP"
    elif p_chg < -0.15 and net_oi_chg > 0:
        oi_buildup = "SHORT_BUILDUP"
    elif p_chg > 0.15 and net_oi_chg < 0:
        oi_buildup = "SHORT_COVERING"
    elif p_chg < -0.15 and net_oi_chg < 0:
        oi_buildup = "LONG_UNWINDING"
    else:
        oi_buildup = "MIXED_OI"

    # 3. OI Target Reference
    if oi_wall_strike and float(oi_wall_strike) > 0:
        oi_target = round(float(oi_wall_strike), 2)
    elif spot > 0:
        if side_u == "BULLISH":
            oi_target = round(spot * 1.015, 2)
        elif side_u == "BEARISH":
            oi_target = round(spot * 0.985, 2)
        else:
            oi_target = round(spot, 2)
    else:
        oi_target = 0.0

    # 4. Execution Metrics (TWAP / POV / Slippage Estimate)
    qty_i = max(int(order_qty or 0), 0)
    mins_i = max(int(duration_minutes or 1), 1)
    adv = max(float(avg_daily_vol or 1.0), 1.0)
    sp_pct = max(float(spread_pct or 0.0), 0.0)

    twap_slices = max(min(mins_i // 5, qty_i), 1) if qty_i > 0 else 1
    twap_slice_qty = max(qty_i // twap_slices, 1) if qty_i > 0 else 0

    # Assumed ~390 trading minutes in NSE session
    est_window_vol = adv * (mins_i / 390.0)
    pov_pct = round((qty_i / est_window_vol) * 100.0, 2) if est_window_vol > 0 and qty_i > 0 else 0.0

    # Simple impact model: half-spread + small participation impact
    impact_pct = min(pov_pct * 0.02, 0.50)
    est_slippage_pct = round((sp_pct * 0.5) + impact_pct, 3)
    est_slippage_per_unit = round(spot * (est_slippage_pct / 100.0), 2) if spot > 0 else 0.0

    return {
        "symbol": symbol,
        "pcr": pcr,
        "oi_buildup": oi_buildup,
        "oi_target": oi_target,
        "chain_summary": {
            "oi_buildup": oi_buildup,
            "pcr": pcr,
            "call_oi": call_oi,
            "put_oi": put_oi,
        },
        "execution": {
            "style": "VWAP/TWAP" if pov_pct >= 2.0 else "LIMIT/TWAP",
            "twap_slices": twap_slices,
            "twap_slice_qty": twap_slice_qty,
            "pov_participation_pct": pov_pct,
            "est_slippage_pct": est_slippage_pct,
            "est_slippage_per_unit": est_slippage_per_unit,
        },
    }
