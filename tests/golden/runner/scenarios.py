from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "src"
TESTS = ROOT / "tests"
for path in (SRC, TESTS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from atl.backtest.engine import BarBacktestEngine
from atl.config.models import ExecutionConfig
from atl.diagnostics.rules import build_diagnosis
from atl.evaluation.complexity import structural_complexity_report
from atl.evaluation.metrics import evaluate_backtest
from atl.execution.protocol import execution_model_summary
from atl.reporting.contracts import summary_contract
from helpers import FixedSignalStrategy, SingleTradeStrategy, make_ohlcv_frame

SCENARIOS_DIR = ROOT / "tests" / "golden" / "scenarios"
EXPECTED_DIR = ROOT / "tests" / "golden" / "expected"


@dataclass(frozen=True)
class GoldenArtifacts:
    summary: dict[str, Any]
    trades: pd.DataFrame
    equity: pd.DataFrame


def scenario_names() -> list[str]:
    return sorted(path.name for path in SCENARIOS_DIR.iterdir() if path.is_dir())


def load_scenario_config(name: str) -> dict[str, Any]:
    path = SCENARIOS_DIR / name / "config.json"
    if not path.exists():
        raise FileNotFoundError(f"Golden scenario config not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def execute_scenario(name: str) -> GoldenArtifacts:
    config = load_scenario_config(name)
    timeframe = config["dataset"]["timeframe"]
    data = _build_dataset(config["dataset_builder"])
    strategy = _build_strategy(config["strategy"])
    parameters = dict(config["strategy"])
    execution = ExecutionConfig(
        initial_capital=float(config["execution"]["initial_capital"]),
        size_fraction=float(config["execution"]["size_fraction"]),
        spread=float(config["execution"]["spread"]),
        commission_per_unit=float(config["execution"]["commission_per_unit"]),
        slippage=float(config["execution"]["slippage"]),
    ).validated()

    result = BarBacktestEngine().run(
        data=data,
        strategy=strategy,
        parameters=parameters,
        execution=execution,
        timeframe=timeframe,
    )
    metrics = evaluate_backtest(result, timeframe=timeframe)
    complexity = structural_complexity_report(strategy.complexity(parameters))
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
        "symbol": config["dataset"]["symbol"],
        "timeframe": timeframe,
        "start": pd.Timestamp(data["timestamp"].iloc[0]).isoformat(),
        "end": pd.Timestamp(data["timestamp"].iloc[-1]).isoformat(),
        "source": "golden_synthetic",
        "data_kind": "ohlcv",
        "rows": len(data),
        "cache_parquet_path": f"synthetic://{name}/data.parquet",
        "cache_metadata_path": f"synthetic://{name}/data.metadata.json",
        "quality": result.execution_stats.get("data_quality", {"bar_count": len(data)}),
    }
    diagnosis = build_diagnosis(metrics=metrics, complexity=complexity, robustness=robustness, dataset=dataset_summary)
    execution_summary = {
        **execution_model_summary(execution),
        "engine_stats": result.execution_stats,
    }
    summary = summary_contract(
        run_id=f"golden_{name}",
        strategy_name=strategy.name,
        dataset=dataset_summary,
        execution=execution_summary,
        parameters=parameters,
        metrics=metrics,
        complexity=complexity,
        robustness=robustness,
        diagnosis=diagnosis,
        artifacts={
            "summary_json": "summary.json",
            "trades_csv": "trades.csv",
            "equity_csv": "equity.csv",
            "robustness_json": None,
        },
    )
    return GoldenArtifacts(summary=summary, trades=result.trades.copy(), equity=result.equity_curve.copy())


def expected_paths(name: str) -> dict[str, Path]:
    base = EXPECTED_DIR / name
    return {
        "base": base,
        "summary": base / "summary.json",
        "trades": base / "trades.csv",
        "equity": base / "equity.csv",
    }


def _build_dataset(builder_name: str) -> pd.DataFrame:
    builders = {
        "trend_up": _trend_up,
        "trend_down": _trend_down,
        "flat_market": _flat_market,
        "gap_against_position": _gap_against_position,
        "sl_tp_same_bar": _sl_tp_same_bar,
        "zero_trade": _zero_trade,
        "cost_flip": _cost_flip,
    }
    try:
        return builders[builder_name]()
    except KeyError as exc:
        supported = ", ".join(sorted(builders))
        raise ValueError(f"Unknown golden dataset builder '{builder_name}'. Supported: {supported}") from exc


def _build_strategy(spec: dict[str, Any]):
    kind = spec["kind"]
    if kind == "single_trade":
        return SingleTradeStrategy(
            side=spec["side"],
            entry_signal_index=int(spec["entry_signal_index"]),
            exit_signal_index=int(spec["exit_signal_index"]),
        )
    if kind == "fixed_signal":
        return FixedSignalStrategy(pd.DataFrame(spec["signals"]))
    raise ValueError(f"Unknown golden strategy kind '{kind}'.")


def _base_times(count: int) -> pd.DatetimeIndex:
    return pd.date_range("2024-01-01", periods=count, freq="5min", tz="UTC")


def _trend_up() -> pd.DataFrame:
    return make_ohlcv_frame(
        timestamps=_base_times(5),
        opens=[100.0, 101.0, 102.0, 103.0, 104.0],
        highs=[100.4, 101.4, 102.4, 103.4, 104.4],
        lows=[99.6, 100.6, 101.6, 102.6, 103.6],
        closes=[100.2, 101.2, 102.2, 103.2, 104.2],
    )


def _trend_down() -> pd.DataFrame:
    return make_ohlcv_frame(
        timestamps=_base_times(5),
        opens=[104.0, 103.0, 102.0, 101.0, 100.0],
        highs=[104.4, 103.4, 102.4, 101.4, 100.4],
        lows=[103.6, 102.6, 101.6, 100.6, 99.6],
        closes=[103.8, 102.8, 101.8, 100.8, 99.8],
    )


def _flat_market() -> pd.DataFrame:
    return make_ohlcv_frame(
        timestamps=_base_times(5),
        opens=[100.0, 100.1, 99.9, 100.05, 99.95],
        highs=[100.2, 100.2, 100.1, 100.15, 100.05],
        lows=[99.8, 99.9, 99.7, 99.95, 99.85],
        closes=[100.05, 99.95, 100.0, 99.98, 100.0],
    )


def _gap_against_position() -> pd.DataFrame:
    return make_ohlcv_frame(
        timestamps=_base_times(4),
        opens=[100.0, 100.0, 98.0, 98.0],
        highs=[100.2, 100.4, 98.5, 98.2],
        lows=[99.8, 99.6, 97.5, 97.8],
        closes=[100.0, 100.1, 98.1, 98.0],
    )


def _sl_tp_same_bar() -> pd.DataFrame:
    return make_ohlcv_frame(
        timestamps=_base_times(3),
        opens=[100.0, 100.0, 100.0],
        highs=[100.2, 101.5, 100.1],
        lows=[99.8, 98.5, 99.9],
        closes=[100.0, 100.2, 100.0],
    )


def _zero_trade() -> pd.DataFrame:
    return make_ohlcv_frame(
        timestamps=_base_times(4),
        opens=[100.0, 100.0, 100.0, 100.0],
        highs=[100.1, 100.1, 100.1, 100.1],
        lows=[99.9, 99.9, 99.9, 99.9],
        closes=[100.0, 100.0, 100.0, 100.0],
    )


def _cost_flip() -> pd.DataFrame:
    return make_ohlcv_frame(
        timestamps=_base_times(5),
        opens=[100.0, 100.0, 100.1, 100.3, 100.4],
        highs=[100.2, 100.2, 100.3, 100.5, 100.6],
        lows=[99.8, 99.8, 99.9, 100.1, 100.2],
        closes=[100.0, 100.05, 100.15, 100.25, 100.35],
    )
