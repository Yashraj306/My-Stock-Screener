from typing import Any
import pandas as pd


def classify_oi_buildup(
    price_chg_pct: float,
    ce_oi_chg: float = 0.0,
    pe_oi_chg: float = 0.0,
) -> str:
    """
    Classifies F&O positioning from price move and OI change.
    Analytical classification only; not trading advice.
    """
    p_chg = float(price_chg_pct or 0.0)
    net_oi_shift = float(ce_oi_chg or 0.0) + float(pe_oi_chg or 0.0)

    if abs(p_chg) < 0.15 and abs(net_oi_shift) < 1.0:
        return "NEUTRAL_OI"
    if p_chg >= 0.15 and net_oi_shift > 0:
        return "LONG_BUILDUP"
    if p_chg <= -0.15 and net_oi_shift > 0:
        return "SHORT_BUILDUP"
    if p_chg >= 0.15 and net_oi_shift < 0:
        return "SHORT_COVERING"
    if p_chg <= -0.15 and net_oi_shift < 0:
        return "LONG_UNWINDING"
    return "MIXED_OI"


def analyze_chain(chain_df: pd.DataFrame | None, spot: float) -> dict[str, Any]:
    """
    Summarizes option-chain metrics (PCR, Max Pain, OI walls, and OI targets).
    """
    s = float(spot or 0.0)
    if chain_df is None or getattr(chain_df, "empty", True) or s <= 0:
        return {
            "chain_available": False,
            "pcr": None,
            "max_pain": None,
            "immediate_support": None,
            "immediate_resistance": None,
            "oi_target_bull": None,
            "oi_target_bear": None,
            "oi_build_up": "NO_CHAIN",
            "ce_oi_delta": 0.0,
            "pe_oi_delta": 0.0,
        }

    df = chain_df.copy()
    strikes = pd.to_numeric(df.get("strike"), errors="coerce").fillna(0.0)
    ce_oi = pd.to_numeric(df.get("ce_oi"), errors="coerce").fillna(0.0)
    pe_oi = pd.to_numeric(df.get("pe_oi"), errors="coerce").fillna(0.0)

    valid_mask = strikes > 0
    strikes = strikes[valid_mask]
    ce_oi = ce_oi[valid_mask]
    pe_oi = pe_oi[valid_mask]

    if strikes.empty:
        return {
            "chain_available": False,
            "pcr": None,
            "max_pain": None,
            "immediate_support": None,
            "immediate_resistance": None,
            "oi_target_bull": None,
            "oi_target_bear": None,
            "oi_build_up": "NO_CHAIN",
            "ce_oi_delta": 0.0,
            "pe_oi_delta": 0.0,
        }

    tot_ce = float(ce_oi.sum())
    tot_pe = float(pe_oi.sum())
    pcr = round(tot_pe / tot_ce, 2) if tot_ce > 0 else None

    # Max Pain approximation: strike minimizing total intrinsic option payoff
    unique_strikes = sorted(set(float(x) for x in strikes.tolist()))
    best_strike = None
    min_pain = None
    for k in unique_strikes:
        call_pain = sum(max(0.0, k - float(st)) * float(oi) for st, oi in zip(strikes, ce_oi))
        put_pain = sum(max(0.0, float(st) - k) * float(oi) for st, oi in zip(strikes, pe_oi))
        total_pain = call_pain + put_pain
        if min_pain is None or total_pain < min_pain:
            min_pain = total_pain
            best_strike = round(k, 2)

    # Support = highest PE OI strike at/below spot; Resistance = highest CE OI strike at/above spot
    put_pairs = [(float(st), float(oi)) for st, oi in zip(strikes, pe_oi) if float(st) <= s * 1.002]
    call_pairs = [(float(st), float(oi)) for st, oi in zip(strikes, ce_oi) if float(st) >= s * 0.998]

    imm_sup = round(max(put_pairs, key=lambda x: x[1])[0], 2) if put_pairs else None
    imm_res = round(min(call_pairs, key=lambda x: x[1])[0], 2) if call_pairs else None

    above_calls = [float(st) for st, oi in call_pairs if float(st) > s]
    below_puts = [float(st) for st, oi in put_pairs if float(st) < s]

    oi_target_bull = round(min(above_calls), 2) if above_calls else imm_res
    oi_target_bear = round(max(below_puts), 2) if below_puts else imm_sup

    ce_oi_delta = 0.0
    pe_oi_delta = 0.0
    for col_name, attr in (("ce_oi", "ce"), ("pe_oi", "pe")):
        chg_col = f"{col_name}_chg"
        prev_col = f"prev_{col_name}"
        if chg_col in df.columns:
            val = float(pd.to_numeric(df[chg_col], errors="coerce").fillna(0.0).sum())
        elif col_name in df.columns and prev_col in df.columns:
            cur_s = pd.to_numeric(df[col_name], errors="coerce").fillna(0.0).sum()
            prv_s = pd.to_numeric(df[prev_col], errors="coerce").fillna(0.0).sum()
            val = float(cur_s - prv_s)
        else:
            val = 0.0
        if attr == "ce":
            ce_oi_delta = val
        else:
            pe_oi_delta = val

    return {
        "chain_available": True,
        "pcr": pcr,
        "max_pain": best_strike,
        "immediate_support": imm_sup,
        "immediate_resistance": imm_res,
        "oi_target_bull": oi_target_bull,
        "oi_target_bear": oi_target_bear,
        "oi_build_up": classify_oi_buildup(0.0, ce_oi_delta, pe_oi_delta),
        "ce_oi_delta": round(ce_oi_delta, 0),
        "pe_oi_delta": round(pe_oi_delta, 0),
    }


def enrich_chain_summary(
    chain_summary: dict[str, Any] | None,
    price_chg_pct: float,
    chain_df: pd.DataFrame | None = None,
) -> dict[str, Any]:
    """
    Enriches analyze_chain() output with price-aware OI buildup classification.
    """
    out: dict[str, Any] = dict(chain_summary or {})
    ce_oi_delta = float(out.get("ce_oi_delta") or 0.0)
    pe_oi_delta = float(out.get("pe_oi_delta") or 0.0)

    if chain_df is not None and not getattr(chain_df, "empty", True):
        for col_name, attr in (("ce_oi", "ce"), ("pe_oi", "pe")):
            chg_col = f"{col_name}_chg"
            prev_col = f"prev_{col_name}"
            if chg_col in chain_df.columns:
                val = float(pd.to_numeric(chain_df[chg_col], errors="coerce").fillna(0.0).sum())
                if attr == "ce":
                    ce_oi_delta = val
                else:
                    pe_oi_delta = val
            elif col_name in chain_df.columns and prev_col in chain_df.columns:
                cur_s = pd.to_numeric(chain_df[col_name], errors="coerce").fillna(0.0).sum()
                prv_s = pd.to_numeric(chain_df[prev_col], errors="coerce").fillna(0.0).sum()
                val = float(cur_s - prv_s)
                if attr == "ce":
                    ce_oi_delta = val
                else:
                    pe_oi_delta = val

    out["oi_buildup"] = classify_oi_buildup(
        price_chg_pct=price_chg_pct,
        ce_oi_chg=ce_oi_delta,
        pe_oi_chg=pe_oi_delta,
    )
    out["ce_oi_delta"] = round(ce_oi_delta, 0)
    out["pe_oi_delta"] = round(pe_oi_delta, 0)
    return out
