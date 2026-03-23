from __future__ import annotations

import pandas as pd

from atl.data.normalization import normalize_ohlcv


def test_normalize_ohlcv_sorts_deduplicates_and_standardizes_columns() -> None:
    frame = pd.DataFrame(
        {
            "Timestamp": ["2024-01-01T00:05:00Z", "2024-01-01T00:00:00Z", "2024-01-01T00:05:00Z"],
            "Open": [2.0, 1.0, 2.1],
            "High": [2.5, 1.5, 2.6],
            "Low": [1.8, 0.8, 1.9],
            "Close": [2.2, 1.2, 2.3],
            "Volume": [20, 10, 21],
        }
    )

    normalized = normalize_ohlcv(frame)

    assert list(normalized.columns) == ["timestamp", "open", "high", "low", "close", "volume"]
    assert len(normalized) == 2
    assert normalized.iloc[0]["open"] == 1.0
    assert normalized.iloc[1]["open"] == 2.1
    assert str(normalized["timestamp"].dtype).startswith("datetime64[ns, UTC]")
