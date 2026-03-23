from __future__ import annotations

from dataclasses import dataclass
from statistics import mean, median
from typing import Any

import pandas as pd

from atl.backtest.engine import BarBacktestEngine
from atl.config.models import ExecutionConfig, WalkForwardConfig
from atl.data.quality import validate_backtest_data
from atl.evaluation.metrics import evaluate_backtest
from atl.strategies.base import BaseStrategy


@dataclass(frozen=True)
class WalkForwardWindow:
    index: int
    train_start: int
    train_end: int
    validation_start: int
    validation_end: int
    test_start: int
    test_end: int

    def total_end(self) -> int:
        return self.test_end


@dataclass(frozen=True)
class WalkForwardResult:
    windows: list[dict[str, Any]]
    aggregated_metrics: dict[str, Any]
    config: dict[str, Any]


def generate_walkforward_windows(data: pd.DataFrame, config: WalkForwardConfig) -> list[WalkForwardWindow]:
    config = config.validated()
    bar_count = len(data)
    minimum_required = config.train_bars + config.validation_bars + config.test_bars
    if bar_count < minimum_required:
        raise ValueError(
            "Dataset is too short for the requested walk-forward configuration: "
            f"have {bar_count} bars, need at least {minimum_required}."
        )

    windows: list[WalkForwardWindow] = []
    start = 0
    index = 0
    while start + minimum_required <= bar_count:
        train_start = start
        train_end = train_start + config.train_bars
        validation_start = train_end
        validation_end = validation_start + config.validation_bars
        test_start = validation_end
        test_end = test_start + config.test_bars
        windows.append(
            WalkForwardWindow(
                index=index,
                train_start=train_start,
                train_end=train_end,
                validation_start=validation_start,
                validation_end=validation_end,
                test_start=test_start,
                test_end=test_end,
            )
        )
        start += config.step_bars
        index += 1

    if not windows:
        raise ValueError("Walk-forward configuration produced zero windows after validation.")
    return windows


def run_walkforward(
    data: pd.DataFrame,
    strategy: BaseStrategy,
    parameters: dict[str, Any],
    execution: ExecutionConfig,
    timeframe: str,
    config: WalkForwardConfig,
) -> WalkForwardResult:
    execution = execution.validated()
    config = config.validated()
    validate_backtest_data(data.reset_index(drop=True), timeframe=timeframe)
    windows = generate_walkforward_windows(data, config)
    engine = BarBacktestEngine()
    window_outputs: list[dict[str, Any]] = []

    for window in windows:
        train_frame = _slice_frame(data, window.train_start, window.train_end)
        validation_frame = _slice_frame(data, window.validation_start, window.validation_end)
        test_frame = _slice_frame(data, window.test_start, window.test_end)

        train_result = engine.run(train_frame, strategy=strategy, parameters=parameters, execution=execution, timeframe=timeframe)
        validation_result = engine.run(validation_frame, strategy=strategy, parameters=parameters, execution=execution, timeframe=timeframe)
        test_result = engine.run(test_frame, strategy=strategy, parameters=parameters, execution=execution, timeframe=timeframe)

        train_metrics = evaluate_backtest(train_result, timeframe=timeframe)
        validation_metrics = evaluate_backtest(validation_result, timeframe=timeframe)
        test_metrics = evaluate_backtest(test_result, timeframe=timeframe)

        window_outputs.append(
            {
                "window_index": window.index,
                "train": _partition_summary(train_frame, window.train_start, window.train_end, train_metrics, config.min_trade_count_per_partition),
                "validation": _partition_summary(
                    validation_frame,
                    window.validation_start,
                    window.validation_end,
                    validation_metrics,
                    config.min_trade_count_per_partition,
                ),
                "test": _partition_summary(test_frame, window.test_start, window.test_end, test_metrics, config.min_trade_count_per_partition),
                "degradation": {
                    "train_to_validation_return_change": validation_metrics["net_return"] - train_metrics["net_return"],
                    "train_to_test_return_change": test_metrics["net_return"] - train_metrics["net_return"],
                    "validation_to_test_return_change": test_metrics["net_return"] - validation_metrics["net_return"],
                },
            }
        )

    aggregated = aggregate_walkforward_results(window_outputs, min_trade_count=config.min_trade_count_per_partition)
    return WalkForwardResult(
        windows=window_outputs,
        aggregated_metrics=aggregated,
        config={
            "train_bars": config.train_bars,
            "validation_bars": config.validation_bars,
            "test_bars": config.test_bars,
            "step_bars": config.step_bars,
            "min_trade_count_per_partition": config.min_trade_count_per_partition,
            "anchored": config.anchored,
            "parameter_mode": config.parameter_mode,
            "semantics": {
                "window_mode": "rolling",
                "partition_index_boundary": "[start_index_inclusive, end_index_exclusive)",
                "step_applies_to": "train_window_start",
                "partial_final_window_policy": "reject",
            },
        },
    )


def aggregate_walkforward_results(windows: list[dict[str, Any]], min_trade_count: int) -> dict[str, Any]:
    if not windows:
        raise ValueError("Cannot aggregate walk-forward results for zero windows.")

    train_metrics = [window["train"]["metrics"] for window in windows]
    validation_metrics = [window["validation"]["metrics"] for window in windows]
    test_metrics = [window["test"]["metrics"] for window in windows]
    test_returns = [metrics["net_return"] for metrics in test_metrics]
    test_drawdowns = [metrics["max_drawdown"] for metrics in test_metrics]
    test_profit_factors = [metrics["profit_factor"] for metrics in test_metrics if metrics["profit_factor"] is not None]
    test_trade_counts = [metrics["trade_count"] for metrics in test_metrics]
    test_net_profits = [metrics["net_profit"] for metrics in test_metrics]
    positive_test_profits = [value for value in test_net_profits if value > 0]
    train_to_test_changes = [window["degradation"]["train_to_test_return_change"] for window in windows]
    insufficient_test_windows = sum(not window["test"]["sufficient_trades"] for window in windows)
    sufficient_test_windows = len(windows) - insufficient_test_windows
    profitable_test_windows = sum(metrics["net_profit"] > 0 for metrics in test_metrics)
    profitable_sufficient_test_windows = sum(
        window["test"]["metrics"]["net_profit"] > 0 and window["test"]["sufficient_trades"] for window in windows
    )
    non_positive_test_windows = sum(metrics["net_profit"] <= 0 for metrics in test_metrics)
    positive_train_window_count = sum(metrics["net_return"] > 0 for metrics in train_metrics)

    return {
        "window_count": len(windows),
        "profitable_test_window_count": profitable_test_windows,
        "profitable_test_window_pct": profitable_test_windows / len(windows),
        "sufficient_test_window_count": sufficient_test_windows,
        "profitable_sufficient_test_window_count": profitable_sufficient_test_windows,
        "profitable_sufficient_test_window_pct": (
            profitable_sufficient_test_windows / sufficient_test_windows if sufficient_test_windows > 0 else None
        ),
        "unprofitable_or_flat_test_window_count": non_positive_test_windows,
        "insufficient_test_window_count": insufficient_test_windows,
        "mean_train_return": _safe_mean([metrics["net_return"] for metrics in train_metrics]),
        "median_train_return": _safe_median([metrics["net_return"] for metrics in train_metrics]),
        "mean_validation_return": _safe_mean([metrics["net_return"] for metrics in validation_metrics]),
        "median_validation_return": _safe_median([metrics["net_return"] for metrics in validation_metrics]),
        "mean_test_return": _safe_mean(test_returns),
        "median_test_return": _safe_median(test_returns),
        "test_return_std": _safe_std(test_returns),
        "best_test_return": max(test_returns),
        "worst_test_return": min(test_returns),
        "median_test_drawdown": _safe_median(test_drawdowns),
        "worst_test_drawdown": min(test_drawdowns),
        "mean_test_profit_factor": _safe_mean(test_profit_factors),
        "median_test_profit_factor": _safe_median(test_profit_factors),
        "median_train_to_test_return_change": _safe_median(train_to_test_changes),
        "mean_train_to_test_return_change": _safe_mean(train_to_test_changes),
        "test_trade_count_distribution": {
            "min": min(test_trade_counts),
            "median": _safe_median(test_trade_counts),
            "mean": _safe_mean(test_trade_counts),
            "max": max(test_trade_counts),
        },
        "test_side_consistency": {
            "mean_long_net_profit": _safe_mean([metrics["long_net_profit"] for metrics in test_metrics]),
            "mean_short_net_profit": _safe_mean([metrics["short_net_profit"] for metrics in test_metrics]),
            "windows_with_long_trades": sum(metrics["long_trade_count"] > 0 for metrics in test_metrics),
            "windows_with_short_trades": sum(metrics["short_trade_count"] > 0 for metrics in test_metrics),
        },
        "test_profit_concentration_top_1_share": _profit_share(positive_test_profits, top_n=1),
        "test_profit_concentration_top_2_share": _profit_share(positive_test_profits, top_n=2),
        "stability": {
            "test_return_sign_changes": _sign_changes(test_returns),
            "test_windows_meeting_min_trade_count_pct": (len(windows) - insufficient_test_windows) / len(windows),
            "positive_train_window_count": positive_train_window_count,
            "train_to_test_positive_retention_pct": _positive_retention(train_metrics, test_metrics),
        },
        "interpretation_thresholds": {
            "min_trade_count_per_partition": min_trade_count,
        },
    }


def _slice_frame(data: pd.DataFrame, start: int, end: int) -> pd.DataFrame:
    return data.iloc[start:end].reset_index(drop=True).copy()


def _partition_summary(
    frame: pd.DataFrame,
    start_index: int,
    end_index: int,
    metrics: dict[str, Any],
    min_trade_count: int,
) -> dict[str, Any]:
    return {
        "range": {
            "start_index": start_index,
            "start_index_inclusive": start_index,
            "end_index_exclusive": end_index,
            "end_index_inclusive": end_index - 1,
            "bar_count": int(len(frame)),
            "start": pd.Timestamp(frame["timestamp"].iloc[0]).isoformat(),
            "start_timestamp": pd.Timestamp(frame["timestamp"].iloc[0]).isoformat(),
            "end": pd.Timestamp(frame["timestamp"].iloc[-1]).isoformat(),
            "end_timestamp": pd.Timestamp(frame["timestamp"].iloc[-1]).isoformat(),
        },
        "metrics": metrics,
        "sufficient_trades": metrics["trade_count"] >= min_trade_count,
    }


def _safe_mean(values: list[float]) -> float | None:
    return float(mean(values)) if values else None


def _safe_median(values: list[float]) -> float | None:
    return float(median(values)) if values else None


def _safe_std(values: list[float]) -> float | None:
    if not values:
        return None
    series = pd.Series(values, dtype=float)
    return float(series.std(ddof=0))


def _profit_share(values: list[float], top_n: int) -> float | None:
    if not values:
        return None
    ordered = sorted(values, reverse=True)
    return float(sum(ordered[:top_n]) / sum(ordered))


def _sign_changes(values: list[float]) -> int:
    non_zero = [1 if value > 0 else -1 if value < 0 else 0 for value in values]
    changes = 0
    previous = None
    for value in non_zero:
        if value == 0:
            continue
        if previous is not None and value != previous:
            changes += 1
        previous = value
    return changes


def _positive_retention(train_metrics: list[dict[str, Any]], test_metrics: list[dict[str, Any]]) -> float | None:
    qualifying = 0
    retained = 0
    for train_metric, test_metric in zip(train_metrics, test_metrics):
        if train_metric["net_return"] > 0:
            qualifying += 1
            if test_metric["net_return"] > 0:
                retained += 1
    if qualifying == 0:
        return None
    return retained / qualifying
