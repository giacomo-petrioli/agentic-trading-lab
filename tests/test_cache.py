from __future__ import annotations

import pandas as pd

from atl.data.cache import CacheKey, ParquetDataCache
from atl.utils.paths import ensure_project_dirs


def test_cache_round_trip(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("ATL_BASE_DIR", str(tmp_path))
    ensure_project_dirs()

    cache = ParquetDataCache()
    key = CacheKey(symbol="XAUUSD", timeframe="M5", start="2024-01-01", end="2024-01-02")
    frame = pd.DataFrame(
        {
            "timestamp": pd.date_range("2024-01-01", periods=3, freq="5min", tz="UTC"),
            "open": [1.0, 1.1, 1.2],
            "high": [1.1, 1.2, 1.3],
            "low": [0.9, 1.0, 1.1],
            "close": [1.05, 1.15, 1.25],
            "volume": [100, 110, 120],
        }
    )

    cache.write(key, frame, metadata={"source": "test"})
    loaded = cache.read(key)

    assert loaded.parquet_path.exists()
    assert loaded.metadata_path.exists()
    assert loaded.metadata["source"] == "test"
    pd.testing.assert_frame_equal(loaded.data.reset_index(drop=True), frame.reset_index(drop=True))
