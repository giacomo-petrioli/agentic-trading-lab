from __future__ import annotations

import pandas as pd
import pytest

from atl.backtest.engine import BarBacktestEngine
from atl.config.models import ExecutionConfig
from helpers import FixedSignalStrategy, make_ohlcv_frame


def test_same_bar_stop_and_target_collision_uses_conservative_stop() -> None:
    data = make_ohlcv_frame(
        timestamps=pd.date_range("2024-01-01", periods=3, freq="5min", tz="UTC"),
        opens=[100.0, 100.0, 100.0],
        highs=[100.2, 101.5, 100.1],
        lows=[99.8, 98.5, 99.9],
        closes=[100.0, 100.2, 100.0],
    )
    signals = pd.DataFrame(
        {
            "entry_long": [True, False, False],
            "entry_short": [False, False, False],
            "exit_long": [False, False, False],
            "exit_short": [False, False, False],
            "stop_distance": [1.0, 1.0, 1.0],
            "take_profit_distance": [1.0, 1.0, 1.0],
        }
    )

    result = BarBacktestEngine().run(
        data=data,
        strategy=FixedSignalStrategy(signals),
        parameters={},
        execution=ExecutionConfig(initial_capital=10_000.0, size_fraction=0.10),
        timeframe="M5",
    )

    assert len(result.trades) == 1
    trade = result.trades.iloc[0]
    assert trade["exit_reason"] == "stop_loss"
    assert trade["exit_price"] == 99.0


def test_spread_can_turn_nominal_winner_into_loser() -> None:
    data = make_ohlcv_frame(
        timestamps=pd.date_range("2024-01-01", periods=3, freq="5min", tz="UTC"),
        opens=[100.0, 100.0, 100.1],
        highs=[100.1, 100.2, 100.2],
        lows=[99.9, 99.9, 100.0],
        closes=[100.0, 100.05, 100.1],
    )
    signals = pd.DataFrame(
        {
            "entry_long": [True, False, False],
            "entry_short": [False, False, False],
            "exit_long": [False, True, False],
            "exit_short": [False, False, False],
            "stop_distance": [5.0, 5.0, 5.0],
            "take_profit_distance": [5.0, 5.0, 5.0],
        }
    )

    result = BarBacktestEngine().run(
        data=data,
        strategy=FixedSignalStrategy(signals),
        parameters={},
        execution=ExecutionConfig(initial_capital=10_000.0, size_fraction=0.10, spread=0.4),
        timeframe="M5",
    )

    assert len(result.trades) == 1
    assert result.trades.iloc[0]["net_pnl"] < 0


def test_stop_can_trigger_immediately_after_entry() -> None:
    data = make_ohlcv_frame(
        timestamps=pd.date_range("2024-01-01", periods=3, freq="5min", tz="UTC"),
        opens=[100.0, 100.0, 100.0],
        highs=[100.1, 100.1, 100.1],
        lows=[99.9, 99.2, 99.9],
        closes=[100.0, 99.5, 100.0],
    )
    signals = pd.DataFrame(
        {
            "entry_long": [True, False, False],
            "entry_short": [False, False, False],
            "exit_long": [False, False, False],
            "exit_short": [False, False, False],
            "stop_distance": [0.5, 0.5, 0.5],
            "take_profit_distance": [5.0, 5.0, 5.0],
        }
    )

    result = BarBacktestEngine().run(
        data=data,
        strategy=FixedSignalStrategy(signals),
        parameters={},
        execution=ExecutionConfig(initial_capital=10_000.0, size_fraction=0.10),
        timeframe="M5",
    )

    trade = result.trades.iloc[0]
    assert trade["exit_reason"] == "stop_loss"
    assert trade["exit_index"] == 1
    assert trade["bars_held"] == 0


def test_gap_through_stop_fills_at_adverse_open() -> None:
    data = make_ohlcv_frame(
        timestamps=pd.date_range("2024-01-01", periods=4, freq="5min", tz="UTC"),
        opens=[100.0, 100.0, 98.0, 98.0],
        highs=[100.2, 100.4, 98.5, 98.2],
        lows=[99.8, 99.6, 97.5, 97.8],
        closes=[100.0, 100.1, 98.1, 98.0],
    )
    signals = pd.DataFrame(
        {
            "entry_long": [True, False, False, False],
            "entry_short": [False, False, False, False],
            "exit_long": [False, False, False, False],
            "exit_short": [False, False, False, False],
            "stop_distance": [1.0, 1.0, 1.0, 1.0],
            "take_profit_distance": [5.0, 5.0, 5.0, 5.0],
        }
    )

    result = BarBacktestEngine().run(
        data=data,
        strategy=FixedSignalStrategy(signals),
        parameters={},
        execution=ExecutionConfig(initial_capital=10_000.0, size_fraction=0.10),
        timeframe="M5",
    )

    trade = result.trades.iloc[0]
    assert trade["exit_reason"] == "stop_loss_gap"
    assert trade["exit_price"] == 98.0


def test_final_bar_entry_signal_is_ignored_without_trade() -> None:
    data = make_ohlcv_frame(
        timestamps=pd.date_range("2024-01-01", periods=3, freq="5min", tz="UTC"),
        opens=[100.0, 100.0, 100.0],
        highs=[100.1, 100.1, 100.1],
        lows=[99.9, 99.9, 99.9],
        closes=[100.0, 100.0, 100.0],
    )
    signals = pd.DataFrame(
        {
            "entry_long": [False, False, True],
            "entry_short": [False, False, False],
            "exit_long": [False, False, False],
            "exit_short": [False, False, False],
            "stop_distance": [1.0, 1.0, 1.0],
            "take_profit_distance": [1.0, 1.0, 1.0],
        }
    )

    result = BarBacktestEngine().run(
        data=data,
        strategy=FixedSignalStrategy(signals),
        parameters={},
        execution=ExecutionConfig(initial_capital=10_000.0, size_fraction=0.10),
        timeframe="M5",
    )

    assert result.trades.empty
    assert result.execution_stats["ignored_final_bar_entry_signals"] == 1


def test_invalid_sub_timeframe_spacing_is_rejected() -> None:
    data = make_ohlcv_frame(
        timestamps=pd.to_datetime(
            ["2024-01-01T00:00:00Z", "2024-01-01T00:01:00Z", "2024-01-01T00:05:00Z"],
            utc=True,
        ),
        opens=[100.0, 100.0, 100.0],
        highs=[100.1, 100.1, 100.1],
        lows=[99.9, 99.9, 99.9],
        closes=[100.0, 100.0, 100.0],
    )
    signals = pd.DataFrame(
        {
            "entry_long": [False, False, False],
            "entry_short": [False, False, False],
            "exit_long": [False, False, False],
            "exit_short": [False, False, False],
            "stop_distance": [1.0, 1.0, 1.0],
            "take_profit_distance": [1.0, 1.0, 1.0],
        }
    )

    with pytest.raises(ValueError, match="smaller than the declared timeframe"):
        BarBacktestEngine().run(
            data=data,
            strategy=FixedSignalStrategy(signals),
            parameters={},
            execution=ExecutionConfig(initial_capital=10_000.0, size_fraction=0.10),
            timeframe="M5",
        )
