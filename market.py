from typing import Any
import pandas as pd
import yfinance as yf

INDEX_SYMBOLS: set[str] = {"NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX", "MIDCPNIFTY", "NIFTYNXT50", "BANKEX"}

SECTOR_MAP: dict[str, str] = {
    "HDFCBANK": "BANK",
    "ICICIBANK": "BANK",
    "SBIN": "BANK",
    "AXISBANK": "BANK",
    "KOTAKBANK": "BANK",
    "INDUSINDBK": "BANK",
    "BANKBARODA": "BANK",
    "PNB": "BANK",
    "CANBK": "BANK",
    "UNIONBANK": "BANK",
    "INDIANB": "BANK",
    "AUBANK": "BANK",
    "FEDERALBNK": "BANK",
    "IDFCFIRSTB": "BANK",
    "BANDHANBNK": "BANK",
    "RBLBANK": "BANK",
    "BAJFINANCE": "FINANCE",
    "BAJAJFINSV": "FINANCE",
    "CHOLAFIN": "FINANCE",
    "SHRIRAMFIN": "FINANCE",
    "MUTHOOTFIN": "FINANCE",
    "MANAPPURAM": "FINANCE",
    "PFC": "FINANCE",
    "RECLTD": "FINANCE",
    "SBILIFE": "FINANCE",
    "HDFCLIFE": "FINANCE",
    "ICICIPRULI": "FINANCE",
    "ICICIGI": "FINANCE",
    "BAJAJHLDNG": "FINANCE",
    "ANGELONE": "FINANCE",
    "BSE": "FINANCE",
    "CDSL": "FINANCE",
    "MCX": "FINANCE",
    "CAMS": "FINANCE",
    "KFINTECH": "FINANCE",
    "MOTILALOFS": "FINANCE",
    "IEX": "FINANCE",
    "TCS": "IT",
    "INFY": "IT",
    "WIPRO": "IT",
    "HCLTECH": "IT",
    "TECHM": "IT",
    "LTIM": "IT",
    "COFORGE": "IT",
    "PERSISTENT": "IT",
    "MPHASIS": "IT",
    "OFSS": "IT",
    "KPITTECH": "IT",
    "TATAELXSI": "IT",
    "CYIENT": "IT",
    "NAUKRI": "IT",
    "RELIANCE": "ENERGY",
    "ONGC": "ENERGY",
    "NTPC": "ENERGY",
    "POWERGRID": "ENERGY",
    "COALINDIA": "ENERGY",
    "IOC": "ENERGY",
    "BPCL": "ENERGY",
    "HINDPETRO": "ENERGY",
    "PETRONET": "ENERGY",
    "IGL": "ENERGY",
    "MGL": "ENERGY",
    "GAIL": "ENERGY",
    "TATAPOWER": "ENERGY",
    "ADANIGREEN": "ENERGY",
    "ADANIPOWER": "ENERGY",
    "JSWENERGY": "ENERGY",
    "NHPC": "ENERGY",
    "SJVN": "ENERGY",
    "SUZLON": "ENERGY",
    "INOXWIND": "ENERGY",
    "ADANIPORTS": "INFRA",
    "ADANIENT": "INFRA",
    "LT": "INFRA",
    "SIEMENS": "INFRA",
    "ABB": "INFRA",
    "CGPOWER": "INFRA",
    "CUMMINSIND": "INFRA",
    "THERMAX": "INFRA",
    "KAYNES": "INFRA",
    "BHEL": "INFRA",
    "HAL": "INFRA",
    "BEL": "INFRA",
    "MAZDOCK": "INFRA",
    "COCHINSHIP": "INFRA",
    "GRSE": "INFRA",
    "BDL": "INFRA",
    "RVNL": "INFRA",
    "IRFC": "INFRA",
    "IRCTC": "INFRA",
    "CONCOR": "INFRA",
    "GMRINFRA": "INFRA",
    "INDIGO": "INFRA",
    "TATAMOTORS": "AUTO",
    "M&M": "AUTO",
    "MARUTI": "AUTO",
    "BAJAJ-AUTO": "AUTO",
    "EICHERMOT": "AUTO",
    "HEROMOTOCO": "AUTO",
    "ASHOKLEY": "AUTO",
    "TVSMOTOR": "AUTO",
    "MOTHERSON": "AUTO",
    "BHARATFORG": "AUTO",
    "BOSCHLTD": "AUTO",
    "MRF": "AUTO",
    "APOLLOTYRE": "AUTO",
    "BALKRISIND": "AUTO",
    "ESCORTS": "AUTO",
    "EXIDEIND": "AUTO",
    "SONACOMS": "AUTO",
    "TATASTEEL": "METAL",
    "JSWSTEEL": "METAL",
    "HINDALCO": "METAL",
    "VEDL": "METAL",
    "JINDALSTEL": "METAL",
    "NMDC": "METAL",
    "NATIONALUM": "METAL",
    "SUNPHARMA": "PHARMA",
    "CIPLA": "PHARMA",
    "DRREDDY": "PHARMA",
    "DIVISLAB": "PHARMA",
    "LUPIN": "PHARMA",
    "AUROPHARMA": "PHARMA",
    "TORNTPHARM": "PHARMA",
    "ZYDUSLIFE": "PHARMA",
    "LAURUSLABS": "PHARMA",
    "BIOCON": "PHARMA",
    "ALKEM": "PHARMA",
    "MANKIND": "PHARMA",
    "GLENMARK": "PHARMA",
    "APOLLOHOSP": "PHARMA",
    "MAXHEALTH": "PHARMA",
    "FORTIS": "PHARMA",
    "ITC": "FMCG",
    "HINDUNILVR": "FMCG",
    "NESTLEIND": "FMCG",
    "BRITANNIA": "FMCG",
    "DABUR": "FMCG",
    "GODREJCP": "FMCG",
    "MARICO": "FMCG",
    "COLPAL": "FMCG",
    "TATACONSUM": "FMCG",
    "VBL": "FMCG",
    "UBL": "FMCG",
    "UNITDSPR": "FMCG",
    "ULTRACEMCO": "CEMENT",
    "GRASIM": "CEMENT",
    "AMBUJACEM": "CEMENT",
    "ACC": "CEMENT",
    "SHREECEM": "CEMENT",
    "DALBHARAT": "CEMENT",
    "JKCEMENT": "CEMENT",
    "DLF": "REALTY",
    "GODREJPROP": "REALTY",
    "OBEROIRLTY": "REALTY",
    "PRESTIGE": "REALTY",
    "PHOENIXLTD": "REALTY",
    "LODHA": "REALTY",
    "TITAN": "CONSUMER",
    "TRENT": "CONSUMER",
    "DMART": "CONSUMER",
    "KALYANKJIL": "CONSUMER",
    "ASIANPAINT": "CONSUMER",
    "BERGEPAINT": "CONSUMER",
    "PIDILITIND": "CONSUMER",
    "HAVELLS": "CONSUMER",
    "VOLTAS": "CONSUMER",
    "BLUESTARCO": "CONSUMER",
    "CROMPTON": "CONSUMER",
    "POLYCAB": "CONSUMER",
    "KEI": "CONSUMER",
    "DIXON": "CONSUMER",
    "JUBLFOOD": "CONSUMER",
    "ZOMATO": "CONSUMER",
    "PAYTM": "CONSUMER",
    "POLICYBZR": "CONSUMER",
    "DELHIVERY": "CONSUMER",
    "NYKAA": "CONSUMER",
    "INDHOTEL": "CONSUMER",
    "EIHOTEL": "CONSUMER",
    "BHARTIARTL": "TELECOM",
    "INDUSTOWER": "TELECOM",
    "IDEA": "TELECOM",
    "TATACOMM": "TELECOM",
    "SOLARINDS": "CHEMICALS",
    "PIIND": "CHEMICALS",
    "SRF": "CHEMICALS",
    "DEEPAKNTR": "CHEMICALS",
    "NAVINFLUOR": "CHEMICALS",
    "TATACHEM": "CHEMICALS",
    "AARTIIND": "CHEMICALS",
}


def get_sector_for_symbol(symbol: str) -> str:
    sym_u = str(symbol or "").strip().upper()
    if sym_u in INDEX_SYMBOLS:
        return "INDEX"
    return SECTOR_MAP.get(sym_u, "OTHER")


def compute_sector_strength(candles: dict[str, pd.DataFrame]) -> list[dict[str, Any]]:
    """
    Computes average 1-day percentage move per sector across all available equity candles.
    """
    buckets: dict[str, list[float]] = {}
    for sym, df in (candles or {}).items():
        sym_u = str(sym or "").strip().upper()
        if sym_u in INDEX_SYMBOLS:
            continue
        if df is None or getattr(df, "empty", True) or len(df) < 2:
            continue
        sec = get_sector_for_symbol(sym_u)
        closes = pd.to_numeric(df["Close"], errors="coerce").dropna()
        if len(closes) < 2:
            continue
        prev_c = float(closes.iloc[-2])
        last_c = float(closes.iloc[-1])
        if prev_c <= 0:
            continue
        chg = ((last_c / prev_c) - 1.0) * 100.0
        buckets.setdefault(sec, []).append(chg)

    out: list[dict[str, Any]] = []
    for sec, vals in buckets.items():
        if not vals:
            continue
        avg = sum(vals) / len(vals)
        out.append({
            "name": sec,
            "raw_avg": round(avg, 2),
            "avg_move": f"{avg:+.2f}%",
            "count": len(vals),
        })

    out.sort(key=lambda x: abs(float(x.get("raw_avg") or 0.0)), reverse=True)
    return out


def compute_relative_strength(candles: dict[str, pd.DataFrame]) -> dict[str, dict[str, float]]:
    """
    Computes 5-day and 20-day return and relative strength vs NIFTY.
    """
    nifty_df = (candles or {}).get("NIFTY")
    n5, n20 = 0.0, 0.0
    if nifty_df is not None and not getattr(nifty_df, "empty", True):
        nc = pd.to_numeric(nifty_df["Close"], errors="coerce").dropna()
        if len(nc) >= 6 and float(nc.iloc[-6]) > 0:
            n5 = ((float(nc.iloc[-1]) / float(nc.iloc[-6])) - 1.0) * 100.0
        if len(nc) >= 21 and float(nc.iloc[-21]) > 0:
            n20 = ((float(nc.iloc[-1]) / float(nc.iloc[-21])) - 1.0) * 100.0

    rs_map: dict[str, dict[str, float]] = {}
    for sym, df in (candles or {}).items():
        if df is None or getattr(df, "empty", True):
            continue
        c = pd.to_numeric(df["Close"], errors="coerce").dropna()
        r5 = ((float(c.iloc[-1]) / float(c.iloc[-6])) - 1.0) * 100.0 if (len(c) >= 6 and float(c.iloc[-6]) > 0) else 0.0
        r20 = ((float(c.iloc[-1]) / float(c.iloc[-21])) - 1.0) * 100.0 if (len(c) >= 21 and float(c.iloc[-21]) > 0) else 0.0
        rs_5d = r5 - n5
        rs_20d = r20 - n20
        rs_score = 0.6 * rs_5d + 0.4 * rs_20d
        rs_map[str(sym).strip().upper()] = {
            "ret_5d_pct": round(r5, 2),
            "ret_20d_pct": round(r20, 2),
            "rs_5d": round(rs_5d, 2),
            "rs_20d": round(rs_20d, 2),
            "rs_score": round(rs_score, 2),
        }
    return rs_map


def fetch_global_cues() -> list[dict[str, Any]]:
    """
    Fetches key global benchmark cues safely; returns empty list if blocked or offline.
    """
    tickers = {
        "S&P 500": "^GSPC",
        "NASDAQ": "^IXIC",
        "DOW": "^DJI",
        "INDIA VIX": "^INDIAVIX",
        "CRUDE": "CL=F",
    }
    cues: list[dict[str, Any]] = []
    for label, tk in tickers.items():
        try:
            df = yf.download(tk, period="5d", interval="1d", progress=False, threads=False, timeout=4)
            if df is None or getattr(df, "empty", True):
                continue
            c = pd.to_numeric(df["Close"], errors="coerce").dropna()
            if len(c) >= 2 and float(c.iloc[-2]) > 0:
                last_v = float(c.iloc[-1])
                chg = ((last_v / float(c.iloc[-2])) - 1.0) * 100.0
                cues.append({
                    "name": label,
                    "last": round(last_v, 2),
                    "change_pct": round(chg, 2),
                })
        except Exception:
            continue
    return cues
