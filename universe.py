import gzip
import io
import json
import logging
from typing import Any
import pandas as pd
import requests

UPSTOX_COMPLETE_MASTER_URL = "https://assets.upstox.com/market-quote/instruments/exchange/complete.json.gz"
UPSTOX_NSE_MASTER_URL = "https://assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz"
UPSTOX_BSE_MASTER_URL = "https://assets.upstox.com/market-quote/instruments/exchange/BSE.json.gz"

INDEX_KEYS: dict[str, str] = {
    "NIFTY": "NSE_INDEX|Nifty 50",
    "BANKNIFTY": "NSE_INDEX|Nifty Bank",
    "FINNIFTY": "NSE_INDEX|Nifty Fin Service",
    "SENSEX": "BSE_INDEX|SENSEX",
}

# Fallback high-liquidity NSE + BSE universe (auto-expanded from Upstox Master at runtime)
BASE_STOCKS_UNIVERSE: list[str] = [
    "NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX",
    "RELIANCE", "TCS", "HDFCBANK", "ICICIBANK", "INFY", "BHARTIARTL", "SBIN",
    "LT", "AXISBANK", "KOTAKBANK", "BAJFINANCE", "HINDUNILVR", "ITC", "MARUTI",
    "M&M", "SUNPHARMA", "TITAN", "TATAMOTORS", "NTPC", "ULTRACEMCO", "ADANIPORTS",
    "ADANIENT", "POWERGRID", "ONGC", "COALINDIA", "BAJAJFINSV", "BAJAJ-AUTO",
    "HCLTECH", "WIPRO", "TECHM", "LTIM", "TATASTEEL", "JSWSTEEL", "HINDALCO",
    "VEDL", "JINDALSTEL", "TRENT", "BEL", "HAL", "MAZDOCK", "COCHINSHIP",
    "GRSE", "BDL", "RVNL", "IRFC", "IRCTC", "BHEL", "PFC", "RECLTD",
    "INDIGO", "DIXON", "PERSISTENT", "COFORGE", "MPHASIS", "OFSS", "POLYCAB",
    "KEI", "SIEMENS", "ABB", "CGPOWER", "CUMMINSIND", "THERMAX", "KAYNES",
    "ANGELONE", "BSE", "CDSL", "MCX", "CAMS", "KFINTECH", "MOTILALOFS",
    "CHOLAFIN", "SHRIRAMFIN", "MUTHOOTFIN", "MANAPPURAM", "SBILIFE", "HDFCLIFE",
    "ICICIPRULI", "ICICIGI", "BAJAJHLDNG", "SOLARINDS", "PIIND", "SRF",
    "DEEPAKNTR", "NAVINFLUOR", "TATACHEM", "AARTIIND", "DIVISLAB", "DRREDDY",
    "CIPLA", "LUPIN", "AUROPHARMA", "TORNTPHARM", "ZYDUSLIFE", "APOLLOHOSP",
    "MAXHEALTH", "FORTIS", "ALKEM", "MANKIND", "GLENMARK", "LAURUSLABS",
    "EICHERMOT", "HEROMOTOCO", "TVSMOTOR", "ASHOKLEY", "MOTHERSON", "BHARATFORG",
    "BOSCHLTD", "MRF", "APOLLOTYRE", "BALKRISIND", "ESCORTS", "EXIDEIND",
    "ASIANPAINT", "PIDILITIND", "BERGEPAINT", "HAVELLS", "VOLTAS", "BLUESTARCO",
    "CROMPTON", "DMART", "TITAN", "KALYANKJIL", "JUBLFOOD", "ZOMATO",
    "NAUKRI", "PAYTM", "POLICYBZR", "DELHIVERY", "NYKAA", "TATACONSUM",
    "NESTLEIND", "BRITANNIA", "VBL", "UBL", "UNITDSPR", "GODREJCP",
    "DABUR", "MARICO", "COLPAL", "GRASIM", "AMBUJACEM", "ACC",
    "SHREECEM", "DALBHARAT", "JKCEMENT", "DLF", "GODREJPROP", "OBEROIRLTY",
    "PRESTIGE", "PHOENIXLTD", "LODHA", "INDHOTEL", "EIHOTEL", "CONCOR",
    "GAIL", "IOC", "BPCL", "HINDPETRO", "PETRONET", "IGL", "MGL",
    "TATAPOWER", "ADANIGREEN", "ADANIPOWER", "JSWENERGY", "NHPC", "SJVN",
    "SUZLON", "INOXWIND", "IEX", "TATAELXSI", "KPITTECH", "CYIENT",
    "SONACOMS", "SUZLON", "GMRINFRA", "INDUSTOWER", "IDEA", "TATACOMM",
    "BANKBARODA", "PNB", "CANBK", "UNIONBANK", "INDIANB", "AUBANK",
    "FEDERALBNK", "IDFCFIRSTB", "BANDHANBNK", "RBLBANK", "INDUSINDBK",
]

BSE_STOCKS_UNIVERSE: list[str] = ["SENSEX"]
LOT_SIZES: dict[str, int] = {
    "NIFTY": 75,
    "BANKNIFTY": 30,
    "FINNIFTY": 65,
    "SENSEX": 20,
}

_MASTER_DF_CACHE: pd.DataFrame | None = None
_UNIVERSE_CACHE: dict[str, Any] = {}


def _load_upstox_master_df() -> pd.DataFrame:
    global _MASTER_DF_CACHE
    if _MASTER_DF_CACHE is not None and not _MASTER_DF_CACHE.empty:
        return _MASTER_DF_CACHE

    for url in (UPSTOX_COMPLETE_MASTER_URL, UPSTOX_NSE_MASTER_URL):
        try:
            resp = requests.get(url, timeout=12)
            if resp.status_code != 200 or not resp.content:
                continue
            with gzip.GzipFile(fileobj=io.BytesIO(resp.content)) as gz:
                raw_records = json.loads(gz.read().decode("utf-8"))
            if isinstance(raw_records, list) and raw_records:
                df = pd.DataFrame(raw_records)
                _MASTER_DF_CACHE = df
                return df
        except Exception as exc:
            logging.debug("Upstox master fetch failed (%s): %s", url, exc)

    _MASTER_DF_CACHE = pd.DataFrame()
    return _MASTER_DF_CACHE


def build_dynamic_universe() -> dict[str, Any]:
    """
    Loads ALL NSE & BSE F&O option stocks + liquid NSE/BSE equities from Upstox master.
    """
    if _UNIVERSE_CACHE:
        return _UNIVERSE_CACHE

    df = _load_upstox_master_df()
    eq_key_map: dict[str, str] = dict(INDEX_KEYS)
    fo_symbols: set[str] = set()
    all_symbols: list[str] = list(dict.fromkeys(BASE_STOCKS_UNIVERSE))

    if df is not None and not df.empty:
        seg_col = df["segment"].astype(str) if "segment" in df.columns else pd.Series("", index=df.index)
        inst_col = df["instrument_type"].astype(str) if "instrument_type" in df.columns else pd.Series("", index=df.index)
        sym_col = df["trading_symbol"].astype(str) if "trading_symbol" in df.columns else pd.Series("", index=df.index)
        name_col = df["name"].astype(str) if "name" in df.columns else pd.Series("", index=df.index)
        key_col = df["instrument_key"].astype(str) if "instrument_key" in df.columns else pd.Series("", index=df.index)
        lot_col = pd.to_numeric(df["lot_size"], errors="coerce").fillna(1) if "lot_size" in df.columns else pd.Series(1, index=df.index)

        # 1. Extract ALL NSE_FO and BSE_FO underlying stocks & lot sizes
        fo_mask = seg_col.isin(["NSE_FO", "BSE_FO"]) & inst_col.isin(["CE", "PE", "FUT"])
        fo_df = df[fo_mask]
        for idx, row in fo_df.iterrows():
            und = str(row.get("underlying_symbol") or row.get("name") or "").strip().upper()
            if not und or und in {"NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY", "NIFTYNXT50", "SENSEX", "BANKEX"}:
                continue
            fo_symbols.add(und)
            lot_v = int(lot_col.loc[idx] or 1)
            if lot_v > 1 and und not in LOT_SIZES:
                LOT_SIZES[und] = lot_v

        # 2. Map NSE_EQ first, then BSE_EQ fallback for any stock not in NSE_EQ
        nse_eq_df = df[(seg_col == "NSE_EQ") & (inst_col == "EQ")]
        for idx, row in nse_eq_df.iterrows():
            tsym = str(sym_col.loc[idx]).strip().upper()
            ikey = str(key_col.loc[idx]).strip()
            if tsym and ikey:
                eq_key_map[tsym] = ikey

        bse_eq_df = df[(seg_col == "BSE_EQ") & (inst_col.isin(["EQ", "A", "B"]))]
        for idx, row in bse_eq_df.iterrows():
            tsym = str(sym_col.loc[idx]).strip().upper()
            ikey = str(key_col.loc[idx]).strip()
            if tsym and ikey and tsym not in eq_key_map:
                eq_key_map[tsym] = ikey
                if tsym not in BSE_STOCKS_UNIVERSE:
                    BSE_STOCKS_UNIVERSE.append(tsym)

        # Merge all F&O stocks + base universe into master scan list
        merged = list(dict.fromkeys(["NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX"] + sorted(fo_symbols) + all_symbols))
        all_symbols = merged

    _UNIVERSE_CACHE["symbols"] = all_symbols
    _UNIVERSE_CACHE["fo_symbols"] = sorted(fo_symbols)
    _UNIVERSE_CACHE["eq_keys"] = {s: eq_key_map.get(s, "") for s in all_symbols}
    return _UNIVERSE_CACHE


_INIT = build_dynamic_universe()
STOCKS_UNIVERSE: list[str] = _INIT["symbols"]


def eq_keys() -> dict[str, str]:
    data = build_dynamic_universe()
    return dict(data["eq_keys"])


def resolve_upstox_keys_from_master(symbols: list[str]) -> dict[str, str]:
    data = build_dynamic_universe()
    kmap = data["eq_keys"]
    return {s: kmap[s] for s in symbols if kmap.get(s)}


def get_nse_fo_option_stocks(candles: dict[str, pd.DataFrame] | None = None) -> list[str]:
    data = build_dynamic_universe()
    fo_list = list(data.get("fo_symbols") or [])
    if candles is not None:
        return [s for s in fo_list if s in candles]
    return fo_list
