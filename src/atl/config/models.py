from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class DatasetConfig:
    symbol: str
    timeframe: str
    start: str
    end: str

    def validated(self) -> "DatasetConfig":
        if not self.symbol.strip():
            raise ValueError("Dataset symbol must not be empty.")
        if not self.timeframe.strip():
            raise ValueError("Dataset timeframe must not be empty.")
        return self


@dataclass(frozen=True)
class ExecutionConfig:
    initial_capital: float = 10_000.0
    sizing_mode: str = "equity_fraction"
    size_fraction: float = 0.10
    spread: float = 0.0
    commission_per_unit: float = 0.0
    slippage: float = 0.0
    allow_long: bool = True
    allow_short: bool = True

    def validated(self) -> "ExecutionConfig":
        if self.initial_capital <= 0:
            raise ValueError("Initial capital must be positive.")
        if self.sizing_mode != "equity_fraction":
            raise ValueError(f"Unsupported sizing mode '{self.sizing_mode}'.")
        if not 0 < self.size_fraction <= 1:
            raise ValueError("size_fraction must be within (0, 1].")
        if self.spread < 0:
            raise ValueError("Spread must be non-negative.")
        if self.commission_per_unit < 0:
            raise ValueError("commission_per_unit must be non-negative.")
        if self.slippage < 0:
            raise ValueError("Slippage must be non-negative.")
        if not self.allow_long and not self.allow_short:
            raise ValueError("At least one of allow_long or allow_short must be enabled.")
        return self


@dataclass(frozen=True)
class SplitConfig:
    enabled: bool = False
    train_ratio: float = 0.6
    validation_ratio: float = 0.2
    test_ratio: float = 0.2

    def normalized(self) -> "SplitConfig":
        total = self.train_ratio + self.validation_ratio + self.test_ratio
        if total <= 0:
            raise ValueError("Split ratios must sum to a positive value.")
        if self.enabled and min(self.train_ratio, self.validation_ratio, self.test_ratio) < 0:
            raise ValueError("Split ratios must be non-negative.")
        return SplitConfig(
            enabled=self.enabled,
            train_ratio=self.train_ratio / total,
            validation_ratio=self.validation_ratio / total,
            test_ratio=self.test_ratio / total,
        )


@dataclass(frozen=True)
class ArtifactConfig:
    write_trades_csv: bool = True
    write_equity_csv: bool = True


@dataclass(frozen=True)
class WalkForwardConfig:
    train_bars: int
    validation_bars: int
    test_bars: int
    step_bars: int
    min_trade_count_per_partition: int = 10
    anchored: bool = False
    parameter_mode: str = "fixed"

    def validated(self) -> "WalkForwardConfig":
        if self.train_bars <= 0:
            raise ValueError("train_bars must be positive.")
        if self.validation_bars <= 0:
            raise ValueError("validation_bars must be positive.")
        if self.test_bars <= 0:
            raise ValueError("test_bars must be positive.")
        if self.step_bars <= 0:
            raise ValueError("step_bars must be positive.")
        if self.min_trade_count_per_partition < 0:
            raise ValueError("min_trade_count_per_partition must be non-negative.")
        if self.parameter_mode != "fixed":
            raise ValueError("Only parameter_mode='fixed' is supported in the current walk-forward implementation.")
        if self.anchored:
            raise ValueError("anchored=True is not supported yet. Use rolling windows with anchored=False.")
        return self


@dataclass(frozen=True)
class RunConfig:
    strategy_name: str
    dataset: DatasetConfig
    parameters: dict[str, Any] = field(default_factory=dict)
    execution: ExecutionConfig = field(default_factory=ExecutionConfig)
    split: SplitConfig = field(default_factory=SplitConfig)
    artifacts: ArtifactConfig = field(default_factory=ArtifactConfig)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def validated(self) -> "RunConfig":
        self.dataset.validated()
        self.execution.validated()
        self.split.normalized()
        return self
