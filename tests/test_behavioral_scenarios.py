from __future__ import annotations

import pandas as pd
import pytest

from atl.backtest.engine import BarBacktestEngine
from atl.config.models import ExecutionConfig
from atl.strategies.examples import SmaRsiTrendStrategy
from helpers import SingleTradeStrategy, make_ohlcv_frame


def test_monotonic_trends_produce_expected_long_and_short_signs() -> None:
    timestamps = pd.date_range("2024-01-01", periods=5, freq="5min", tz="UTC")
    uptrend = make_ohlcv_frame(
        timestamps=timestamps,
        opens=[100.0, 101.0, 102.0, 103.0, 104.0],
        highs=[100.4, 101.4, 102.4, 103.4, 104.4],
        lows=[99.6, 100.6, 101.6, 102.6, 103.6],
        closes=[100.2, 101.2, 102.2, 103.2, 104.2],
    )
    downtrend = make_ohlcv_frame(
        timestamps=timestamps,
        opens=[104.0, 103.0, 102.0, 101.0, 100.0],
        highs=[104.4, 103.4, 102.4, 101.4, 100.4],
        lows=[103.6, 102.6, 101.6, 100.6, 99.6],
        closes=[103.8, 102.8, 101.8, 100.8, 99.8],
    )
    engine = BarBacktestEngine()
    execution = ExecutionConfig(initial_capital=10_000.0, size_fraction=0.10)

    long_up = engine.run(uptrend, SingleTradeStrategy("long", 0, 2), {}, execution, timeframe="M5")
    short_down = engine.run(downtrend, SingleTradeStrategy("short", 0, 2), {}, execution, timeframe="M5")

    assert long_up.trades.iloc[0]["net_pnl"] > 0
    assert short_down.trades.iloc[0]["net_pnl"] > 0


def test_flat_market_can_produce_zero_trades_for_sample_strategy() -> None:
    data = make_ohlcv_frame(
        timestamps=pd.date_range("2024-01-01", periods=40, freq="5min", tz="UTC"),
        opens=[100.0] * 40,
        highs=[100.1] * 40,
        lows=[99.9] * 40,
        closes=[100.0] * 40,
    )
    strategy = SmaRsiTrendStrategy()
    params = strategy.resolve_parameters(
        {
            "fast_period": 5,
            "slow_period": 10,
            "session_start_hour": 0,
            "session_end_hour": 0,
        }
    )

    result = BarBacktestEngine().run(
        data=data,
        strategy=strategy,
        parameters=params,
        execution=ExecutionConfig(initial_capital=10_000.0, size_fraction=0.10),
        timeframe="M5",
    )

    assert result.trades.empty


def test_gap_dataset_is_reported_in_execution_stats() -> None:
    data = make_ohlcv_frame(
        timestamps=pd.to_datetime(
            [
                "2024-01-01T00:00:00Z",
                "2024-01-01T00:05:00Z",
                "2024-01-01T00:20:00Z",
                "2024-01-01T00:25:00Z",
            ],
            utc=True,
        ),
        opens=[100.0, 100.0, 101.0, 101.0],
        highs=[100.2, 100.2, 101.2, 101.2],
        lows=[99.8, 99.8, 100.8, 100.8],
        closes=[100.0, 100.0, 101.0, 101.0],
    )

    result = BarBacktestEngine().run(
        data=data,
        strategy=SingleTradeStrategy("long", 0, 1),
        parameters={},
        execution=ExecutionConfig(initial_capital=10_000.0, size_fraction=0.10),
        timeframe="M5",
    )

    assert result.execution_stats["data_quality"]["gap_count"] == 1
    assert result.execution_stats["data_quality"]["missing_bar_estimate"] == 2


def test_null_data_fails_with_actionable_message() -> None:
    data = make_ohlcv_frame(
        timestamps=pd.date_range("2024-01-01", periods=3, freq="5min", tz="UTC"),
        opens=[100.0, 100.0, 100.0],
        highs=[100.1, 100.1, 100.1],
        lows=[99.9, 99.9, 99.9],
        closes=[100.0, 100.0, 100.0],
    )
    data.loc[1, "close"] = None

    with pytest.raises(ValueError, match="null values in columns"):
        BarBacktestEngine().run(
            data=data,
            strategy=SingleTradeStrategy("long", 0, 1),
            parameters={},
            execution=ExecutionConfig(initial_capital=10_000.0, size_fraction=0.10),
            timeframe="M5",
        )
