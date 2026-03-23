from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC
from typing import Any

import pandas as pd

from atl.data.normalization import normalize_ohlcv


def _load_mt5_module() -> Any:
    try:
        import MetaTrader5 as mt5
    except ImportError as exc:
        raise RuntimeError(
            "MetaTrader5 is not installed. Install the optional dependency with 'pip install MetaTrader5'."
        ) from exc
    return mt5


def _to_utc_datetime(value: str):
    timestamp = pd.Timestamp(value)
    if timestamp.tzinfo is None:
        timestamp = timestamp.tz_localize(UTC)
    else:
        timestamp = timestamp.tz_convert(UTC)
    return timestamp.to_pydatetime()


@dataclass
class MT5Client:
    initialize_terminal: bool = True

    def fetch_ohlcv(self, symbol: str, timeframe: str, start: str, end: str) -> pd.DataFrame:
        mt5 = _load_mt5_module()
        timeframe_attr = f"TIMEFRAME_{timeframe.upper()}"
        if not hasattr(mt5, timeframe_attr):
            raise ValueError(f"Unsupported MT5 timeframe '{timeframe}'.")

        if self.initialize_terminal and not mt5.initialize():
            raise RuntimeError(f"MetaTrader5 initialize() failed: {mt5.last_error()}")

        start_dt = _to_utc_datetime(start)
        end_dt = _to_utc_datetime(end)

        try:
            rates = mt5.copy_rates_range(symbol, getattr(mt5, timeframe_attr), start_dt, end_dt)
            if rates is None or len(rates) == 0:
                raise RuntimeError(f"No MT5 data returned for {symbol} {timeframe} between {start} and {end}.")
            frame = pd.DataFrame(rates)
            frame["timestamp"] = pd.to_datetime(frame["time"], unit="s", utc=True)
            if "tick_volume" in frame.columns and "volume" not in frame.columns:
                frame["volume"] = frame["tick_volume"]
            normalized = normalize_ohlcv(frame)
            return normalized
        finally:
            if self.initialize_terminal:
                mt5.shutdown()
