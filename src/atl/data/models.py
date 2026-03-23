from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd


@dataclass(frozen=True)
class CachedDataset:
    data: pd.DataFrame
    parquet_path: Path
    metadata_path: Path
    metadata: dict[str, Any]
