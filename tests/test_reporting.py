from __future__ import annotations

import json

import pandas as pd

from atl.backtest.engine import BarBacktestEngine
from atl.config.models import DatasetConfig, ExecutionConfig, RunConfig, WalkForwardConfig
from atl.diagnostics.rules import build_diagnosis, build_walkforward_diagnosis
from atl.evaluation.complexity import structural_complexity_report
from atl.evaluation.metrics import evaluate_backtest
from atl.execution.protocol import execution_model_summary
from atl.reporting.contracts import stringify_artifact_paths, summary_contract, walkforward_summary_contract
from atl.reporting.writers import write_run_artifacts, write_walkforward_artifacts
from atl.robustness.walkforward import run_walkforward
from atl.utils.io import read_json
from helpers import SingleTradeStrategy, make_ohlcv_frame


def test_summary_json_matches_written_trade_and_equity_artifacts(tmp_path) -> None:
    data = make_ohlcv_frame(
        timestamps=pd.date_range("2024-01-01", periods=5, freq="5min", tz="UTC"),
        opens=[100.0, 101.0, 102.0, 103.0, 104.0],
        highs=[100.4, 101.4, 102.4, 103.4, 104.4],
        lows=[99.6, 100.6, 101.6, 102.6, 103.6],
        closes=[100.2, 101.2, 102.2, 103.2, 104.2],
    )
    strategy = SingleTradeStrategy("long", 0, 2)
    config = RunConfig(
        strategy_name=strategy.name,
        dataset=DatasetConfig(symbol="TEST", timeframe="M5", start="2024-01-01", end="2024-01-02"),
    ).validated()

    result = BarBacktestEngine().run(data, strategy, {}, config.execution, timeframe="M5")
    metrics = evaluate_backtest(result, timeframe="M5")
    complexity = structural_complexity_report(strategy.complexity({}))
    robustness = {
        "fragility_score": 0.0,
        "baseline_quality": 0.0,
        "summary_judgment": "not_assessed",
        "assessment_confidence": "low",
        "variants_tested": 0,
        "parameter_sensitivity": [],
        "tested_offsets": [],
        "baseline_metrics": {},
        "stable_parameter_count": 0,
        "mixed_parameter_count": 0,
        "fragile_parameter_count": 0,
    }
    dataset_summary = {
        "symbol": "TEST",
        "timeframe": "M5",
        "start": "2024-01-01",
        "end": "2024-01-02",
        "source": "test",
        "data_kind": "ohlcv",
        "rows": len(data),
        "cache_parquet_path": str(tmp_path / "data.parquet"),
        "cache_metadata_path": str(tmp_path / "data.metadata.json"),
        "quality": result.execution_stats["data_quality"],
    }
    execution_summary = {
        **execution_model_summary(config.execution),
        "engine_stats": result.execution_stats,
    }
    diagnosis = build_diagnosis(metrics=metrics, complexity=complexity, robustness=robustness, dataset=dataset_summary)
    summary = summary_contract(
        run_id="audit_run",
        strategy_name=strategy.name,
        dataset=dataset_summary,
        execution=execution_summary,
        parameters={},
        metrics=metrics,
        complexity=complexity,
        robustness=robustness,
        diagnosis=diagnosis,
        artifacts={},
    )

    artifact_paths = write_run_artifacts(tmp_path, config, result, summary, fragility=None)
    final_summary = summary_contract(
        run_id="audit_run",
        strategy_name=strategy.name,
        dataset=dataset_summary,
        execution=execution_summary,
        parameters={},
        metrics=metrics,
        complexity=complexity,
        robustness=robustness,
        diagnosis=diagnosis,
        artifacts={name: (str(path) if path is not None else None) for name, path in artifact_paths.items()},
    )
    write_run_artifacts(tmp_path, config, result, final_summary, fragility=None)

    summary_json = read_json(tmp_path / "summary.json")
    manifest_json = read_json(tmp_path / "manifest.json")
    trades_csv = pd.read_csv(tmp_path / "trades.csv")
    equity_csv = pd.read_csv(tmp_path / "equity.csv")

    assert summary_json["metrics"]["trade_count"] == len(trades_csv)
    assert round(summary_json["metrics"]["net_profit"], 10) == round(float(equity_csv["equity"].iloc[-1] - config.execution.initial_capital), 10)
    assert round(summary_json["metrics"]["net_profit"], 10) == round(float(trades_csv["net_pnl"].sum()), 10)
    assert summary_json["diagnosis"] == summary_json["diagnosis_details"]["messages"]
    assert manifest_json["execution"] == summary_json["execution"]
    assert manifest_json["dataset"] == summary_json["dataset"]


def test_walkforward_artifacts_are_internally_consistent(tmp_path) -> None:
    data = make_ohlcv_frame(
        timestamps=pd.date_range("2024-01-01", periods=15, freq="5min", tz="UTC"),
        opens=[100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 99.0, 100.0, 102.0, 101.0, 99.0, 100.0, 103.0, 102.0, 101.0],
        highs=[100.2, 100.2, 100.2, 100.2, 100.2, 100.2, 99.2, 100.2, 102.2, 101.2, 99.2, 100.2, 103.2, 102.2, 101.2],
        lows=[99.8, 99.8, 99.8, 99.8, 99.8, 99.8, 98.8, 99.8, 101.8, 100.8, 98.8, 99.8, 102.8, 101.8, 100.8],
        closes=[100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 99.0, 100.0, 102.0, 101.0, 99.0, 100.0, 103.0, 102.0, 101.0],
    )
    strategy = SingleTradeStrategy("long", 0, 1)
    execution = ExecutionConfig(initial_capital=10_000.0, size_fraction=0.1)
    walkforward = run_walkforward(
        data=data,
        strategy=strategy,
        parameters={},
        execution=execution,
        timeframe="M5",
        config=WalkForwardConfig(train_bars=4, validation_bars=2, test_bars=3, step_bars=2, min_trade_count_per_partition=1),
    )
    dataset_summary = {
        "symbol": "TEST",
        "timeframe": "M5",
        "start": "2024-01-01",
        "end": "2024-01-02",
        "source": "test",
        "data_kind": "ohlcv",
        "rows": len(data),
        "cache_parquet_path": str(tmp_path / "data.parquet"),
        "cache_metadata_path": str(tmp_path / "data.metadata.json"),
        "quality": {"bar_count": len(data), "gap_count": 0},
    }
    execution_summary = execution_model_summary(execution)
    complexity = structural_complexity_report(strategy.complexity({}))
    diagnosis = build_walkforward_diagnosis(
        aggregated_metrics=walkforward.aggregated_metrics,
        windows=walkforward.windows,
        walkforward_config=walkforward.config,
    )
    summary = walkforward_summary_contract(
        run_id="walkforward_audit_run",
        strategy_name=strategy.name,
        dataset=dataset_summary,
        walkforward_config=walkforward.config,
        execution=execution_summary,
        parameters={},
        complexity=complexity,
        aggregated_metrics=walkforward.aggregated_metrics,
        windows=walkforward.windows,
        diagnosis=diagnosis,
        artifacts={},
    )

    artifact_paths = write_walkforward_artifacts(tmp_path, summary, walkforward.windows)
    final_summary = walkforward_summary_contract(
        run_id="walkforward_audit_run",
        strategy_name=strategy.name,
        dataset=dataset_summary,
        walkforward_config=walkforward.config,
        execution=execution_summary,
        parameters={},
        complexity=complexity,
        aggregated_metrics=walkforward.aggregated_metrics,
        windows=walkforward.windows,
        diagnosis=diagnosis,
        artifacts=stringify_artifact_paths(artifact_paths),
    )
    write_walkforward_artifacts(tmp_path, final_summary, walkforward.windows)

    summary_json = read_json(tmp_path / "walkforward_summary.json")
    manifest_json = read_json(tmp_path / "manifest.json")
    windows_json = read_json(tmp_path / "walkforward_windows.json")

    assert summary_json["run_id"] == windows_json["run_id"]
    assert summary_json["windows"] == windows_json["windows"]
    assert summary_json["execution"] == windows_json["execution"]
    assert summary_json["walkforward_config"] == windows_json["walkforward_config"]
    assert summary_json["aggregated_metrics"]["window_count"] == windows_json["window_count"]
    assert manifest_json["dataset"] == summary_json["dataset"]
    assert manifest_json["execution"] == summary_json["execution"]
    assert manifest_json["walkforward_config"] == summary_json["walkforward_config"]
