"""
Module 4: Tick-by-Tick Live Feed & Bar Aggregator Engine
Aggregates incoming ticks into live quotes, intraday VWAP, tick delta, and timeframe bars.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Any, Optional


IST = timezone(timedelta(hours=5, minutes=30))


def _bucket_epoch(ts_epoch: float, timeframe_sec: int) -> int:
    return int(ts_epoch // timeframe_sec) * timeframe_sec


@dataclass
class SymbolLiveState:
    symbol: str
    prev_close: float = 0.0
    ltp: float = 0.0
    last_qty: float = 0.0
    day_open: Optional[float] = None
    day_high: Optional[float] = None
    day_low: Optional[float] = None
    cum_vol: float = 0.0
    cum_pv: float = 0.0
    buy_vol: float = 0.0
    sell_vol: float = 0.0
    last_oi: float = 0.0
    last_ts: float = 0.0
    bars_1m: Dict[int, Dict[str, Any]] = field(default_factory=dict)
    bars_5m: Dict[int, Dict[str, Any]] = field(default_factory=dict)


class LiveTickAggregator:
    """
    Maintains real-time tick state per symbol and builds rolling OHLCV + OI bars.
    Plug any broker WebSocket / polling callback into `on_tick(...)`.
    """

    def __init__(self, max_bars_per_symbol: int = 120) -> None:
        self.max_bars = max_bars_per_symbol
        self.symbols: Dict[str, SymbolLiveState] = {}

    def set_prev_close(self, symbol: str, prev_close: float) -> None:
        st = self._get_or_create(symbol)
        st.prev_close = float(prev_close or 0.0)

    def _get_or_create(self, symbol: str) -> SymbolLiveState:
        key = str(symbol).upper().strip()
        if key not in self.symbols:
            self.symbols[key] = SymbolLiveState(symbol=key)
        return self.symbols[key]

    @staticmethod
    def _update_bar_map(
        bar_map: Dict[int, Dict[str, Any]],
        ts_epoch: float,
        timeframe_sec: int,
        ltp: float,
        qty: float,
        oi: float,
        max_bars: int,
    ) -> None:
        bucket = _bucket_epoch(ts_epoch, timeframe_sec)
        bar = bar_map.get(bucket)
        if bar is None:
            bar_map[bucket] = {
                "ts": bucket,
                "time_ist": datetime.fromtimestamp(bucket, tz=IST).strftime("%H:%M:%S"),
                "open": ltp,
                "high": ltp,
                "low": ltp,
                "close": ltp,
                "volume": qty,
                "oi": oi,
                "ticks": 1,
            }
        else:
            bar["high"] = max(bar["high"], ltp)
            bar["low"] = min(bar["low"], ltp)
            bar["close"] = ltp
            bar["volume"] += qty
            bar["oi"] = oi
            bar["ticks"] += 1

        if len(bar_map) > max_bars:
            oldest_keys = sorted(bar_map.keys())[:-max_bars]
            for k in oldest_keys:
                del bar_map[k]

    def on_tick(
        self,
        symbol: str,
        ltp: float,
        qty: float = 1.0,
        oi: float = 0.0,
        ts_epoch: Optional[float] = None,
        prev_close: Optional[float] = None,
    ) -> Dict[str, Any]:
        price = float(ltp or 0.0)
        if price <= 0:
            return {}

        vol_inc = max(float(qty or 0.0), 0.0)
        oi_val = float(oi or 0.0)
        now_ts = float(ts_epoch if ts_epoch is not None else datetime.now(tz=IST).timestamp())

        st = self._get_or_create(symbol)
        if prev_close is not None and float(prev_close) > 0:
            st.prev_close = float(prev_close)

        # Aggressor tick direction vs previous tick LTP
        if st.ltp > 0 and vol_inc > 0:
            if price > st.ltp:
                st.buy_vol += vol_inc
            elif price < st.ltp:
                st.sell_vol += vol_inc

        st.ltp = price
        st.last_qty = vol_inc
        st.last_oi = oi_val
        st.last_ts = now_ts

        if st.day_open is None:
            st.day_open = price
        st.day_high = price if st.day_high is None else max(st.day_high, price)
        st.day_low = price if st.day_low is None else min(st.day_low, price)

        if vol_inc > 0:
            st.cum_vol += vol_inc
            st.cum_pv += price * vol_inc

        self._update_bar_map(st.bars_1m, now_ts, 60, price, vol_inc, oi_val, self.max_bars)
        self._update_bar_map(st.bars_5m, now_ts, 300, price, vol_inc, oi_val, self.max_bars)

        return self.get_quote(symbol)

    def get_quote(self, symbol: str) -> Dict[str, Any]:
        key = str(symbol).upper().strip()
        st = self.symbols.get(key)
        if not st or st.ltp <= 0:
            return {"symbol": key, "ltp": 0.0}

        vwap = (st.cum_pv / st.cum_vol) if st.cum_vol > 0 else st.ltp
        ref = st.prev_close if st.prev_close > 0 else (st.day_open or st.ltp)
        chg = st.ltp - ref
        chg_pct = (chg / ref * 100.0) if ref > 0 else 0.0
        tick_delta = st.buy_vol - st.sell_vol

        bars_1m_sorted = [st.bars_1m[k] for k in sorted(st.bars_1m.keys())]
        bars_5m_sorted = [st.bars_5m[k] for k in sorted(st.bars_5m.keys())]

        return {
            "symbol": st.symbol,
            "ltp": round(st.ltp, 2),
            "prev_close": round(st.prev_close, 2),
            "change": round(chg, 2),
            "change_pct": round(chg_pct, 2),
            "vwap": round(vwap, 2),
            "above_vwap": st.ltp >= vwap,
            "day_open": round(st.day_open or st.ltp, 2),
            "day_high": round(st.day_high or st.ltp, 2),
            "day_low": round(st.day_low or st.ltp, 2),
            "cum_volume": st.cum_vol,
            "oi": st.last_oi,
            "tick_delta": tick_delta,
            "updated_ist": datetime.fromtimestamp(st.last_ts, tz=IST).strftime("%H:%M:%S"),
            "latest_1m_bar": bars_1m_sorted[-1] if bars_1m_sorted else None,
            "bars_1m": bars_1m_sorted[-30:],
            "bars_5m": bars_5m_sorted[-30:],
        }

    def snapshot_all(self) -> Dict[str, Dict[str, Any]]:
        return {sym: self.get_quote(sym) for sym in sorted(self.symbols.keys())}
