from __future__ import annotations

from typing import Any

import pandas as pd

from atl.utils.timeframes import timeframe_to_minutes


def validate_backtest_data(frame: pd.DataFrame, timeframe: str | None = None) -> None:
    required = ("timestamp", "open", "high", "low", "close", "volume")
    missing = [column for column in required if column not in frame.columns]
    if missing:
        raise ValueError(f"Backtest data is missing required columns: {missing}")

    if frame.empty:
        raise ValueError("Backtest data is empty.")

    if frame[list(required)].isnull().any().any():
        null_columns = frame[list(required)].columns[frame[list(required)].isnull().any()].tolist()
        raise ValueError(f"Backtest data contains null values in columns: {null_columns}")

    timestamps = pd.to_datetime(frame["timestamp"], utc=True, errors="raise")
    if not timestamps.is_monotonic_increasing:
        raise ValueError("Backtest data timestamps must be sorted in strictly increasing order.")
    if timestamps.duplicated().any():
        duplicate_count = int(timestamps.duplicated().sum())
        raise ValueError(f"Backtest data contains duplicate timestamps ({duplicate_count} duplicates).")

    numeric_columns = ("open", "high", "low", "close", "volume")
    for column in numeric_columns:
        if not pd.api.types.is_numeric_dtype(frame[column]):
            raise ValueError(f"Backtest data column '{column}' must be numeric.")

    if (frame["open"] <= 0).any() or (frame["high"] <= 0).any() or (frame["low"] <= 0).any() or (frame["close"] <= 0).any():
        raise ValueError("Price columns must be strictly positive.")
    if (frame["volume"] < 0).any():
        raise ValueError("Volume must be non-negative.")
    if (frame["high"] < frame["low"]).any():
        raise ValueError("Found bars with high below low.")
    if (frame["high"] < frame["open"]).any() or (frame["high"] < frame["close"]).any():
        raise ValueError("Found bars with high below open or close.")
    if (frame["low"] > frame["open"]).any() or (frame["low"] > frame["close"]).any():
        raise ValueError("Found bars with low above open or close.")

    if timeframe is not None:
        expected = pd.Timedelta(minutes=timeframe_to_minutes(timeframe))
        deltas = timestamps.diff().dropna()
        if (deltas < expected).any():
            bad_index = int((deltas < expected).idxmax())
            offending_delta = deltas.loc[bad_index]
            raise ValueError(
                "Backtest data contains timestamp spacing smaller than the declared timeframe: "
                f"observed {offending_delta}, expected at least {expected}."
            )


def summarize_data_quality(frame: pd.DataFrame, timeframe: str) -> dict[str, Any]:
    timestamps = pd.to_datetime(frame["timestamp"], utc=True, errors="raise")
    expected = pd.Timedelta(minutes=timeframe_to_minutes(timeframe))
    deltas = timestamps.diff().dropna()

    if deltas.empty:
        return {
            "bar_count": int(len(frame)),
            "expected_bar_seconds": int(expected.total_seconds()),
            "gap_count": 0,
            "missing_bar_estimate": 0,
            "largest_gap_bars": 1.0,
            "coverage_start": timestamps.iloc[0].isoformat(),
            "coverage_end": timestamps.iloc[-1].isoformat(),
        }

    gap_deltas = deltas[deltas > expected]
    missing_bar_estimate = int(sum(max(int(delta / expected) - 1, 0) for delta in gap_deltas))
    largest_gap_multiple = float(max((delta / expected for delta in deltas), default=1.0))
    return {
        "bar_count": int(len(frame)),
        "expected_bar_seconds": int(expected.total_seconds()),
        "gap_count": int((deltas > expected).sum()),
        "missing_bar_estimate": missing_bar_estimate,
        "largest_gap_bars": largest_gap_multiple,
        "coverage_start": timestamps.iloc[0].isoformat(),
        "coverage_end": timestamps.iloc[-1].isoformat(),
    }
