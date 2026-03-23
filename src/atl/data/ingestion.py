from __future__ import annotations

from dataclasses import dataclass

from atl.config.models import DatasetConfig
from atl.data.cache import CacheKey, ParquetDataCache
from atl.data.models import CachedDataset
from atl.mt5.client import MT5Client


@dataclass
class MarketDataService:
    cache: ParquetDataCache
    mt5_client: MT5Client | None = None

    def fetch_or_load(self, dataset: DatasetConfig, force_refresh: bool = False) -> CachedDataset:
        dataset = dataset.validated()
        key = CacheKey(
            symbol=dataset.symbol,
            timeframe=dataset.timeframe,
            start=dataset.start,
            end=dataset.end,
        )
        if not force_refresh and self.cache.exists(key):
            return self.cache.read(key)

        if self.mt5_client is None:
            raise RuntimeError("Requested data refresh but no MT5 client is configured.")

        frame = self.mt5_client.fetch_ohlcv(
            symbol=dataset.symbol,
            timeframe=dataset.timeframe,
            start=dataset.start,
            end=dataset.end,
        )
        metadata = {
            "source": "MetaTrader5",
            "data_kind": "ohlcv",
        }
        return self.cache.write(key, frame, metadata=metadata)
