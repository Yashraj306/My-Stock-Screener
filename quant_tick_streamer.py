"""
Next Module: Live Tick Streamer & Snapshot Updater (`quant_tick_streamer.py`)
Feeds real-time or simulated/REST ticks into `LiveTickAggregator` and periodically
updates live quotes/VWAP/tick_delta inside `docs/data/latest.json`.
"""

from __future__ import annotations
import json
import os
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Callable, Dict, Any, Optional

from quant_live_tick_engine import LiveTickAggregator

IST = timezone(timedelta(hours=5, minutes=30))


class QuantTickStreamer:
    """
    Manages tick-by-tick updates into LiveTickAggregator and syncs live state
    into `latest.json` without breaking existing setup structures.
    """

    def __init__(
        self,
        aggregator: Optional[LiveTickAggregator] = None,
        latest_json_path: str = "docs/data/latest.json",
        flush_interval_sec: float = 5.0,
    ) -> None:
        self.aggregator = aggregator or LiveTickAggregator()
        self.latest_path = Path(latest_json_path)
        self.flush_interval_sec = max(float(flush_interval_sec), 1.0)
        self._last_flush_ts = 0.0

    def ingest_tick(
        self,
        symbol: str,
        ltp: float,
        qty: float = 1.0,
        oi: float = 0.0,
        ts_epoch: Optional[float] = None,
        prev_close: Optional[float] = None,
    ) -> Dict[str, Any]:
        return self.aggregator.on_tick(
            symbol=symbol,
            ltp=ltp,
            qty=qty,
            oi=oi,
            ts_epoch=ts_epoch,
            prev_close=prev_close,
        )

    def flush_to_latest_json(self, force: bool = False) -> bool:
        now = time.time()
        if not force and (now - self._last_flush_ts) < self.flush_interval_sec:
            return False
        if not self.latest_path.exists():
            return False

        try:
            payload = json.loads(self.latest_path.read_text(encoding="utf-8"))
        except Exception:
            return False

        live_snap = self.aggregator.snapshot_all()
        if not live_snap:
            return False

        def _patch_items(items: Any) -> None:
            if not isinstance(items, list):
                return
            for item in items:
                if not isinstance(item, dict):
                    continue
                sym = str(item.get("symbol") or "").upper().strip()
                q = live_snap.get(sym)
                if q and q.get("ltp", 0) > 0:
                    item["ltp"] = q["ltp"]
                    item["close"] = q["ltp"]
                    item["vwap"] = q["vwap"]
                    item["tick_delta"] = q["tick_delta"]
                    item["change_pct"] = q["change_pct"]

        for key in ("options_bullish", "options_bearish", "equity_intraday", "index_trades", "ranked_stocks"):
            _patch_items(payload.get(key))

        setups_obj = payload.get("setups")
        if isinstance(setups_obj, dict):
            _patch_items(setups_obj.get("bullish"))
            _patch_items(setups_obj.get("bearish"))

        payload["live_tick_snapshot"] = live_snap
        payload["live_tick_updated_ist"] = datetime.now(tz=IST).strftime("%Y-%m-%d %H:%M:%S IST")

        self.latest_path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
        self._last_flush_ts = now
        return True

    def run_poll_loop(
        self,
        quote_fetcher: Callable[[], Dict[str, Dict[str, Any]]],
        poll_interval_sec: float = 2.0,
        max_iterations: Optional[int] = None,
    ) -> None:
        """
        Polls a tick/quote callback (e.g. Upstox quote/feed wrapper) continuously,
        aggregates ticks, and flushes updates to `latest.json`.
        """
        iters = 0
        while True:
            if max_iterations is not None and iters >= max_iterations:
                break
            iters += 1

            try:
                batch = quote_fetcher() or {}
                for sym, tick in batch.items():
                    if not isinstance(tick, dict):
                        continue
                    ltp = tick.get("ltp") or tick.get("last_price") or tick.get("close")
                    if ltp is None:
                        continue
                    self.ingest_tick(
                        symbol=sym,
                        ltp=float(ltp),
                        qty=float(tick.get("qty") or tick.get("volume_delta") or tick.get("volume") or 1.0),
                        oi=float(tick.get("oi") or 0.0),
                        prev_close=float(tick.get("prev_close") or 0.0) if tick.get("prev_close") else None,
                    )
                self.flush_to_latest_json(force=False)
            except Exception:
                pass

            time.sleep(max(float(poll_interval_sec), 0.25))


if __name__ == "__main__":
    streamer = QuantTickStreamer(latest_json_path="docs/data/latest.json", flush_interval_sec=5.0)
    print("QuantTickStreamer ready. Attach your Upstox WebSocket / tick callback to `ingest_tick(...)` or `run_poll_loop(...)`.")
