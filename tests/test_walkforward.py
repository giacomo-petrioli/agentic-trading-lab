from __future__ import annotations

import pandas as pd
import pytest

from atl.config.models import ExecutionConfig, WalkForwardConfig
from atl.diagnostics.rules import build_walkforward_diagnosis
from atl.robustness.walkforward import aggregate_walkforward_results, generate_walkforward_windows, run_walkforward
from helpers import SingleTradeStrategy, make_ohlcv_frame


def _walkforward_dataset() -> pd.DataFrame:
    opens = [100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 99.0, 100.0, 102.0, 101.0, 99.0, 100.0, 103.0, 102.0, 101.0]
    highs = [value + 0.2 for value in opens]
    lows = [value - 0.2 for value in opens]
    closes = opens[:]
    return make_ohlcv_frame(
        timestamps=pd.date_range("2024-01-01", periods=len(opens), freq="5min", tz="UTC"),
        opens=opens,
        highs=highs,
        lows=lows,
        closes=closes,
    )


def _sequential_dataset(length: int) -> pd.DataFrame:
    opens = [100.0 + (index * 0.1) for index in range(length)]
    highs = [value + 0.2 for value in opens]
    lows = [value - 0.2 for value in opens]
    closes = [value + 0.05 for value in opens]
    return make_ohlcv_frame(
        timestamps=pd.date_range("2024-02-01", periods=length, freq="5min", tz="UTC"),
        opens=opens,
        highs=highs,
        lows=lows,
        closes=closes,
    )


def test_generate_walkforward_windows_is_deterministic_and_ordered() -> None:
    data = _walkforward_dataset()
    config = WalkForwardConfig(train_bars=4, validation_bars=2, test_bars=3, step_bars=2)

    windows = generate_walkforward_windows(data, config)

    assert [(window.train_start, window.validation_start, window.test_start) for window in windows] == [
        (0, 4, 6),
        (2, 6, 8),
        (4, 8, 10),
        (6, 10, 12),
    ]


def test_generate_walkforward_windows_rejects_partial_final_window_instead_of_truncating() -> None:
    data = _sequential_dataset(15)
    config = WalkForwardConfig(train_bars=4, validation_bars=2, test_bars=3, step_bars=4)

    windows = generate_walkforward_windows(data, config)

    assert [(window.train_start, window.train_end, window.validation_end, window.test_end) for window in windows] == [
        (0, 4, 6, 9),
        (4, 8, 10, 13),
    ]
    assert windows[-1].test_end == 13
    assert len(data) - windows[-1].test_end == 2


@pytest.mark.parametrize(
    ("config", "message"),
    [
        (WalkForwardConfig(train_bars=20, validation_bars=2, test_bars=2, step_bars=1), "Dataset is too short"),
        (WalkForwardConfig(train_bars=0, validation_bars=2, test_bars=2, step_bars=1), "train_bars must be positive"),
        (WalkForwardConfig(train_bars=4, validation_bars=0, test_bars=2, step_bars=1), "validation_bars must be positive"),
        (WalkForwardConfig(train_bars=4, validation_bars=2, test_bars=0, step_bars=1), "test_bars must be positive"),
        (WalkForwardConfig(train_bars=4, validation_bars=2, test_bars=2, step_bars=0), "step_bars must be positive"),
        (
            WalkForwardConfig(train_bars=4, validation_bars=2, test_bars=2, step_bars=1, anchored=True),
            "anchored=True is not supported yet",
        ),
    ],
)
def test_generate_walkforward_windows_rejects_invalid_or_impossible_configs(
    config: WalkForwardConfig,
    message: str,
) -> None:
    data = _walkforward_dataset()

    with pytest.raises(ValueError, match=message):
        generate_walkforward_windows(data, config)


def test_generate_walkforward_windows_handles_step_smaller_and_larger_than_test_length() -> None:
    data = _sequential_dataset(20)

    step_smaller = generate_walkforward_windows(
        data,
        WalkForwardConfig(train_bars=4, validation_bars=2, test_bars=4, step_bars=2),
    )
    step_larger = generate_walkforward_windows(
        data,
        WalkForwardConfig(train_bars=4, validation_bars=2, test_bars=2, step_bars=3),
    )

    assert [window.train_start for window in step_smaller] == [0, 2, 4, 6, 8, 10]
    assert [window.train_start for window in step_larger] == [0, 3, 6, 9, 12]


def test_run_walkforward_returns_expected_summary_and_aggregates() -> None:
    data = _walkforward_dataset()
    result = run_walkforward(
        data=data,
        strategy=SingleTradeStrategy("long", entry_signal_index=0, exit_signal_index=1),
        parameters={},
        execution=ExecutionConfig(initial_capital=10_000.0, size_fraction=0.10),
        timeframe="M5",
        config=WalkForwardConfig(
            train_bars=4,
            validation_bars=2,
            test_bars=3,
            step_bars=2,
            min_trade_count_per_partition=1,
        ),
    )

    assert len(result.windows) == 4
    assert result.aggregated_metrics["window_count"] == 4
    assert result.aggregated_metrics["profitable_test_window_count"] == 2
    assert result.aggregated_metrics["profitable_test_window_pct"] == 0.5
    assert result.aggregated_metrics["profitable_sufficient_test_window_pct"] == 0.5
    assert result.aggregated_metrics["insufficient_test_window_count"] == 0
    assert result.aggregated_metrics["stability"]["test_return_sign_changes"] >= 2
    assert result.config["semantics"]["partial_final_window_policy"] == "reject"
    assert "test_trade_count_distribution" in result.aggregated_metrics


def test_run_walkforward_partition_ranges_and_aggregates_are_coherent() -> None:
    data = _walkforward_dataset()
    config = WalkForwardConfig(
        train_bars=4,
        validation_bars=2,
        test_bars=3,
        step_bars=2,
        min_trade_count_per_partition=1,
    )
    result = run_walkforward(
        data=data,
        strategy=SingleTradeStrategy("long", entry_signal_index=0, exit_signal_index=1),
        parameters={},
        execution=ExecutionConfig(initial_capital=10_000.0, size_fraction=0.10),
        timeframe="M5",
        config=config,
    )

    profitable_windows = 0
    for window in result.windows:
        for partition_name, expected_bar_count in (("train", 4), ("validation", 2), ("test", 3)):
            partition = window[partition_name]
            assert partition["range"]["bar_count"] == expected_bar_count
            assert partition["range"]["start_index"] == partition["range"]["start_index_inclusive"]
            assert partition["range"]["end_index_inclusive"] == partition["range"]["end_index_exclusive"] - 1
            assert partition["range"]["start"] == partition["range"]["start_timestamp"]
            assert partition["range"]["end"] == partition["range"]["end_timestamp"]
        if window["test"]["metrics"]["net_profit"] > 0:
            profitable_windows += 1

    assert profitable_windows == result.aggregated_metrics["profitable_test_window_count"]
    assert sum(window["test"]["sufficient_trades"] for window in result.windows) == result.aggregated_metrics["sufficient_test_window_count"]
    assert result.aggregated_metrics["window_count"] == len(result.windows)


def test_walkforward_positive_retention_is_none_when_no_train_window_is_positive() -> None:
    windows = [
        {
            "window_index": 0,
            "train": {"metrics": {"net_return": -0.02}, "sufficient_trades": True},
            "validation": {"metrics": {"net_return": -0.01}, "sufficient_trades": True},
            "test": {
                "metrics": {
                    "net_return": -0.03,
                    "max_drawdown": -0.03,
                    "profit_factor": None,
                    "trade_count": 0,
                    "net_profit": -30.0,
                    "long_net_profit": 0.0,
                    "short_net_profit": 0.0,
                    "long_trade_count": 0,
                    "short_trade_count": 0,
                },
                "sufficient_trades": False,
            },
            "degradation": {"train_to_test_return_change": -0.01},
        },
        {
            "window_index": 1,
            "train": {"metrics": {"net_return": 0.0}, "sufficient_trades": True},
            "validation": {"metrics": {"net_return": -0.01}, "sufficient_trades": True},
            "test": {
                "metrics": {
                    "net_return": 0.0,
                    "max_drawdown": 0.0,
                    "profit_factor": None,
                    "trade_count": 0,
                    "net_profit": 0.0,
                    "long_net_profit": 0.0,
                    "short_net_profit": 0.0,
                    "long_trade_count": 0,
                    "short_trade_count": 0,
                },
                "sufficient_trades": False,
            },
            "degradation": {"train_to_test_return_change": 0.0},
        },
    ]

    aggregated = aggregate_walkforward_results(windows, min_trade_count=1)

    assert aggregated["stability"]["positive_train_window_count"] == 0
    assert aggregated["stability"]["train_to_test_positive_retention_pct"] is None


def test_walkforward_diagnosis_flags_obvious_temporal_weakness() -> None:
    windows = [
        {
            "window_index": 0,
            "test": {"sufficient_trades": False, "metrics": {"net_profit": 15.0}},
        },
        {
            "window_index": 1,
            "test": {"sufficient_trades": False, "metrics": {"net_profit": -10.0}},
        },
    ]
    diagnosis = build_walkforward_diagnosis(
        aggregated_metrics={
            "window_count": 2,
            "profitable_test_window_pct": 0.0,
            "profitable_test_window_count": 0,
            "sufficient_test_window_count": 2,
            "profitable_sufficient_test_window_count": 0,
            "profitable_sufficient_test_window_pct": 0.0,
            "insufficient_test_window_count": 2,
            "mean_test_return": -0.03,
            "median_test_return": -0.03,
            "mean_train_return": 0.08,
            "mean_train_to_test_return_change": -0.11,
            "median_train_to_test_return_change": -0.10,
            "test_return_std": 0.08,
            "best_test_return": 0.01,
            "worst_test_return": -0.09,
            "test_profit_concentration_top_1_share": 0.8,
            "stability": {"test_return_sign_changes": 2, "positive_train_window_count": 2},
            "test_side_consistency": {"windows_with_long_trades": 2, "windows_with_short_trades": 0},
        },
        windows=windows,
        walkforward_config={"min_trade_count_per_partition": 10},
    )

    findings = {finding["code"]: finding for finding in diagnosis["findings"]}
    codes = set(findings)
    assert "walkforward_too_few_windows" in codes
    assert "walkforward_most_test_windows_unprofitable" in codes
    assert "walkforward_train_test_degradation" in codes
    assert "walkforward_low_trade_windows" in codes
    assert "walkforward_sufficient_windows_still_weak" in codes
    assert findings["walkforward_low_trade_windows"]["evidence"]["insufficient_test_window_indices"] == [0, 1]
