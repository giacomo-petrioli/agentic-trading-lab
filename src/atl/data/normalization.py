from __future__ import annotations

from typing import Iterable

import pandas as pd

REQUIRED_COLUMNS = ("timestamp", "open", "high", "low", "close", "volume")


def normalize_ohlcv(frame: pd.DataFrame) -> pd.DataFrame:
    normalized = frame.copy()
    normalized.columns = [str(col).strip().lower() for col in normalized.columns]

    missing = [col for col in REQUIRED_COLUMNS if col not in normalized.columns]
    if missing:
        raise ValueError(f"Missing required OHLCV columns: {missing}")

    normalized = normalized.loc[:, list(REQUIRED_COLUMNS)].copy()
    normalized["timestamp"] = pd.to_datetime(normalized["timestamp"], utc=True, errors="raise")
    for col in ("open", "high", "low", "close", "volume"):
        normalized[col] = pd.to_numeric(normalized[col], errors="raise")

    normalized = normalized.sort_values("timestamp")
    normalized = normalized.drop_duplicates(subset=["timestamp"], keep="last")

    if normalized[list(REQUIRED_COLUMNS)].isnull().any().any():
        raise ValueError("OHLCV data contains null values after normalization.")
    if (normalized["high"] < normalized["low"]).any():
        raise ValueError("Found bars with high < low.")
    if (normalized["high"] < normalized["open"]).any() or (normalized["high"] < normalized["close"]).any():
        raise ValueError("Found bars with high below open/close.")
    if (normalized["low"] > normalized["open"]).any() or (normalized["low"] > normalized["close"]).any():
        raise ValueError("Found bars with low above open/close.")

    return normalized.reset_index(drop=True)


def ensure_columns(frame: pd.DataFrame, columns: Iterable[str]) -> pd.DataFrame:
    missing = [col for col in columns if col not in frame.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")
    return frame
