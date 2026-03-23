from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from atl.data.models import CachedDataset
from atl.data.normalization import normalize_ohlcv
from atl.utils.io import read_json, write_json
from atl.utils.paths import ensure_project_dirs


@dataclass(frozen=True)
class CacheKey:
    symbol: str
    timeframe: str
    start: str
    end: str

    def stem(self) -> str:
        safe_symbol = self.symbol.replace("/", "_")
        safe_start = self.start.replace(":", "-")
        safe_end = self.end.replace(":", "-")
        return f"{safe_symbol}_{self.timeframe}_{safe_start}_{safe_end}"


class ParquetDataCache:
    def __init__(self, cache_dir: Path | None = None) -> None:
        paths = ensure_project_dirs()
        self.cache_dir = cache_dir or paths.data_cache

    def paths_for(self, key: CacheKey) -> tuple[Path, Path]:
        stem = key.stem()
        return self.cache_dir / f"{stem}.parquet", self.cache_dir / f"{stem}.metadata.json"

    def exists(self, key: CacheKey) -> bool:
        parquet_path, metadata_path = self.paths_for(key)
        return parquet_path.exists() and metadata_path.exists()

    def write(self, key: CacheKey, data: pd.DataFrame, metadata: dict[str, Any]) -> CachedDataset:
        normalized = normalize_ohlcv(data)
        parquet_path, metadata_path = self.paths_for(key)
        parquet_path.parent.mkdir(parents=True, exist_ok=True)
        normalized.to_parquet(parquet_path, index=False)

        enriched_metadata = {
            **metadata,
            "symbol": key.symbol,
            "timeframe": key.timeframe,
            "start": key.start,
            "end": key.end,
            "rows": int(len(normalized)),
            "cached_at": datetime.now(UTC).isoformat(),
            "parquet_path": str(parquet_path),
        }
        write_json(metadata_path, enriched_metadata)
        return CachedDataset(
            data=normalized,
            parquet_path=parquet_path,
            metadata_path=metadata_path,
            metadata=enriched_metadata,
        )

    def read(self, key: CacheKey) -> CachedDataset:
        parquet_path, metadata_path = self.paths_for(key)
        if not parquet_path.exists() or not metadata_path.exists():
            raise FileNotFoundError(f"Cache entry not found for {key.stem()}")
        data = pd.read_parquet(parquet_path)
        normalized = normalize_ohlcv(data)
        metadata = read_json(metadata_path)
        return CachedDataset(
            data=normalized,
            parquet_path=parquet_path,
            metadata_path=metadata_path,
            metadata=metadata,
        )
