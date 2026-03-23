from __future__ import annotations

import pandas as pd

from atl.strategies.base import BaseStrategy, ParameterSpec, StrategyComplexity


def make_ohlcv_frame(
    timestamps: pd.DatetimeIndex,
    opens: list[float],
    highs: list[float],
    lows: list[float],
    closes: list[float],
    volumes: list[float] | None = None,
) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "timestamp": timestamps,
            "open": opens,
            "high": highs,
            "low": lows,
            "close": closes,
            "volume": volumes or [100.0 for _ in opens],
        }
    )


class FixedSignalStrategy(BaseStrategy):
    name = "fixed_signal"
    description = "Test helper strategy with externally supplied signals."
    parameter_specs = ()

    def __init__(self, signals: pd.DataFrame, complexity: StrategyComplexity | None = None) -> None:
        self._signals = signals
        self._complexity = complexity or StrategyComplexity(
            indicator_count=1,
            entry_condition_count=1,
            exit_condition_count=1,
            tunable_parameter_count=0,
            filter_count=0,
        )

    def generate_signals(self, data: pd.DataFrame, params: dict[str, object]) -> pd.DataFrame:
        return self._signals.copy()

    def complexity(self, params: dict[str, object]) -> StrategyComplexity:
        return self._complexity


class NarrowWindowStrategy(BaseStrategy):
    name = "narrow_window"
    description = "Test helper that is intentionally fragile to one parameter."
    parameter_specs = (
        ParameterSpec("trigger_bar", 2, step=1, min_value=1, max_value=4),
    )

    def generate_signals(self, data: pd.DataFrame, params: dict[str, object]) -> pd.DataFrame:
        trigger_bar = int(params["trigger_bar"])
        signals = pd.DataFrame(
            {
                "entry_long": [False] * len(data),
                "entry_short": [False] * len(data),
                "exit_long": [False] * len(data),
                "exit_short": [False] * len(data),
                "stop_distance": [10.0] * len(data),
                "take_profit_distance": [50.0] * len(data),
            }
        )
        if 0 <= trigger_bar < len(data) - 1:
            signals.loc[trigger_bar, "entry_long"] = True
        if 0 <= trigger_bar + 1 < len(data) - 1:
            signals.loc[trigger_bar + 1, "exit_long"] = True
        return signals

    def complexity(self, params: dict[str, object]) -> StrategyComplexity:
        return StrategyComplexity(
            indicator_count=1,
            entry_condition_count=1,
            exit_condition_count=1,
            tunable_parameter_count=1,
            filter_count=0,
        )


class SingleTradeStrategy(BaseStrategy):
    name = "single_trade"
    description = "Test helper that opens once and exits once."
    parameter_specs = ()

    def __init__(self, side: str, entry_signal_index: int = 0, exit_signal_index: int = 1) -> None:
        self.side = side
        self.entry_signal_index = entry_signal_index
        self.exit_signal_index = exit_signal_index

    def generate_signals(self, data: pd.DataFrame, params: dict[str, object]) -> pd.DataFrame:
        signals = pd.DataFrame(
            {
                "entry_long": [False] * len(data),
                "entry_short": [False] * len(data),
                "exit_long": [False] * len(data),
                "exit_short": [False] * len(data),
                "stop_distance": [1000.0] * len(data),
                "take_profit_distance": [1000.0] * len(data),
            }
        )
        entry_column = "entry_long" if self.side == "long" else "entry_short"
        exit_column = "exit_long" if self.side == "long" else "exit_short"
        if 0 <= self.entry_signal_index < len(data):
            signals.loc[self.entry_signal_index, entry_column] = True
        if 0 <= self.exit_signal_index < len(data):
            signals.loc[self.exit_signal_index, exit_column] = True
        return signals

    def complexity(self, params: dict[str, object]) -> StrategyComplexity:
        return StrategyComplexity(
            indicator_count=1,
            entry_condition_count=1,
            exit_condition_count=1,
            tunable_parameter_count=0,
            filter_count=0,
        )
