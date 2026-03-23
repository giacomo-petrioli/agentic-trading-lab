from __future__ import annotations

import pandas as pd

from atl.backtest.engine import BacktestResult
from atl.diagnostics.rules import build_diagnosis
from atl.evaluation.complexity import structural_complexity_report
from atl.evaluation.metrics import evaluate_backtest
from atl.strategies.base import StrategyComplexity


def test_metrics_include_risk_expectancy_and_concentration_fields() -> None:
    trades = pd.DataFrame(
        [
            {
                "side": "long",
                "entry_index": 1,
                "exit_index": 2,
                "entry_time": "2024-01-01T00:05:00+00:00",
                "exit_time": "2024-01-01T00:10:00+00:00",
                "entry_price": 100.0,
                "exit_price": 102.0,
                "quantity": 10.0,
                "gross_pnl": 20.0,
                "net_pnl": 19.0,
                "return_pct": 0.0019,
                "bars_held": 1,
                "exit_reason": "signal_exit",
                "entry_commission": 0.5,
                "exit_commission": 0.5,
            },
            {
                "side": "short",
                "entry_index": 3,
                "exit_index": 4,
                "entry_time": "2024-01-01T00:15:00+00:00",
                "exit_time": "2024-01-01T00:20:00+00:00",
                "entry_price": 101.0,
                "exit_price": 103.0,
                "quantity": 10.0,
                "gross_pnl": -20.0,
                "net_pnl": -21.0,
                "return_pct": -0.0021,
                "bars_held": 1,
                "exit_reason": "signal_exit",
                "entry_commission": 0.5,
                "exit_commission": 0.5,
            },
        ]
    )
    equity_curve = pd.DataFrame(
        {
            "timestamp": pd.date_range("2024-01-01", periods=5, freq="5min", tz="UTC"),
            "equity": [10_000.0, 10_010.0, 10_019.0, 10_010.0, 9_998.0],
            "balance": [10_000.0, 10_000.0, 10_019.0, 10_019.0, 9_998.0],
            "unrealized_pnl": [0.0, 10.0, 0.0, -5.0, 0.0],
            "position_side": [None, "long", None, "short", None],
            "position_quantity": [0.0, 10.0, 0.0, 10.0, 0.0],
        }
    )
    result = BacktestResult(
        strategy_name="test",
        parameters={},
        trades=trades,
        equity_curve=equity_curve,
        final_equity=9_998.0,
        initial_capital=10_000.0,
        execution_stats={},
    )

    metrics = evaluate_backtest(result, timeframe="M5")

    assert metrics["trade_count"] == 2
    assert metrics["expectancy"] == -1.0
    assert metrics["avg_bars_held"] == 1.0
    assert metrics["return_to_drawdown"] is not None
    assert metrics["trade_concentration_top_1_share"] == 1.0
    assert metrics["payoff_ratio"] is not None


def test_complexity_report_scales_with_strategy_structure() -> None:
    simple = structural_complexity_report(
        StrategyComplexity(
            indicator_count=1,
            entry_condition_count=1,
            exit_condition_count=1,
            tunable_parameter_count=1,
            filter_count=0,
        )
    )
    complex_report = structural_complexity_report(
        StrategyComplexity(
            indicator_count=4,
            entry_condition_count=6,
            exit_condition_count=3,
            tunable_parameter_count=8,
            filter_count=3,
            gate_depth=3,
            special_case_count=2,
        )
    )

    assert simple["structural_complexity"] < complex_report["structural_complexity"]
    assert complex_report["judgment"] in {"moderate", "high"}


def test_diagnosis_produces_structured_findings() -> None:
    diagnosis = build_diagnosis(
        metrics={
            "trade_count": 8,
            "max_drawdown": -0.35,
            "return_to_drawdown": 0.4,
            "long_trade_count": 8,
            "short_trade_count": 0,
            "trade_concentration_top_3_share": 0.8,
            "win_rate": 0.65,
            "expectancy": -2.0,
            "net_profit": -15.0,
            "profit_factor": 0.8,
            "splits": {
                "in_sample": {"net_return": 0.10},
                "test": {"net_return": 0.02},
            },
        },
        complexity={"structural_complexity": 82.0},
        robustness={"fragility_score": 67.0, "fragile_parameter_count": 2, "stable_parameter_count": 0},
        dataset={"quality": {"gap_count": 3, "missing_bar_estimate": 9, "largest_gap_bars": 4.0}},
    )

    codes = {finding["code"] for finding in diagnosis["findings"]}
    assert "low_trade_count" in codes
    assert "parameter_fragility" in codes
    assert "out_of_sample_degradation" in codes
    assert "data_gaps_detected" in codes
