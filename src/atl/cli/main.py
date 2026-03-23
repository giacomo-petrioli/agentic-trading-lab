from __future__ import annotations

from pathlib import Path
from typing import Any

import typer

from atl.backtest.engine import BarBacktestEngine
from atl.config.models import ArtifactConfig, DatasetConfig, ExecutionConfig, RunConfig, SplitConfig, WalkForwardConfig
from atl.data.cache import ParquetDataCache
from atl.data.ingestion import MarketDataService
from atl.data.quality import summarize_data_quality
from atl.diagnostics.rules import build_diagnosis, build_walkforward_diagnosis
from atl.evaluation.complexity import structural_complexity_report
from atl.evaluation.metrics import evaluate_backtest
from atl.execution.protocol import execution_model_summary
from atl.mt5.client import MT5Client
from atl.registry.strategies import StrategyRegistry
from atl.reporting.contracts import stringify_artifact_paths, summary_contract, walkforward_summary_contract
from atl.reporting.writers import write_run_artifacts, write_walkforward_artifacts
from atl.robustness.fragility import assess_fragility
from atl.robustness.walkforward import run_walkforward
from atl.utils.ids import make_run_id
from atl.utils.io import json_dumps, read_json
from atl.utils.paths import ensure_project_dirs

app = typer.Typer(help="Agentic Trading Lab CLI")


def _parse_params(param_items: list[str]) -> dict[str, Any]:
    parsed: dict[str, Any] = {}
    for item in param_items:
        if "=" not in item:
            raise typer.BadParameter(f"Invalid parameter override '{item}'. Expected key=value.")
        key, raw_value = item.split("=", 1)
        parsed[key] = _coerce_value(raw_value)
    return parsed


def _coerce_value(raw_value: str) -> Any:
    lowered = raw_value.lower()
    if lowered in {"true", "false"}:
        return lowered == "true"
    try:
        if "." in raw_value:
            return float(raw_value)
        return int(raw_value)
    except ValueError:
        return raw_value


def _run_config(
    strategy_name: str,
    symbol: str,
    timeframe: str,
    start: str,
    end: str,
    params: dict[str, Any],
    initial_capital: float,
    size_fraction: float,
    spread: float,
    commission_per_unit: float,
    slippage: float,
    split: str | None,
    write_trades_csv: bool,
    write_equity_csv: bool,
) -> RunConfig:
    split_config = SplitConfig(enabled=False)
    if split:
        train, validation, test = [float(value) for value in split.split(",")]
        split_config = SplitConfig(enabled=True, train_ratio=train, validation_ratio=validation, test_ratio=test)

    return RunConfig(
        strategy_name=strategy_name,
        dataset=DatasetConfig(symbol=symbol, timeframe=timeframe, start=start, end=end),
        parameters=params,
        execution=ExecutionConfig(
            initial_capital=initial_capital,
            size_fraction=size_fraction,
            spread=spread,
            commission_per_unit=commission_per_unit,
            slippage=slippage,
        ),
        split=split_config,
        artifacts=ArtifactConfig(write_trades_csv=write_trades_csv, write_equity_csv=write_equity_csv),
    ).validated()


@app.command("fetch-data")
def fetch_data(
    symbol: str = typer.Option(...),
    timeframe: str = typer.Option(...),
    start: str = typer.Option(...),
    end: str = typer.Option(...),
    force_refresh: bool = typer.Option(False, "--force-refresh"),
) -> None:
    ensure_project_dirs()
    service = MarketDataService(cache=ParquetDataCache(), mt5_client=MT5Client())
    cached = service.fetch_or_load(
        DatasetConfig(symbol=symbol, timeframe=timeframe, start=start, end=end),
        force_refresh=force_refresh,
    )
    typer.echo(
        json_dumps(
            {
                "parquet_path": str(cached.parquet_path),
                "metadata_path": str(cached.metadata_path),
                "rows": len(cached.data),
            },
        )
    )


@app.command("run-backtest")
def run_backtest(
    strategy: str = typer.Option(..., "--strategy"),
    symbol: str = typer.Option(...),
    timeframe: str = typer.Option(...),
    start: str = typer.Option(...),
    end: str = typer.Option(...),
    param: list[str] = typer.Option([], "--param"),
    refresh_data: bool = typer.Option(False, "--refresh-data"),
    initial_capital: float = typer.Option(10_000.0),
    size_fraction: float = typer.Option(0.10),
    spread: float = typer.Option(0.0),
    commission_per_unit: float = typer.Option(0.0),
    slippage: float = typer.Option(0.0),
    split: str | None = typer.Option(None, help="Comma-separated ratios, e.g. 0.6,0.2,0.2"),
    write_trades_csv: bool = typer.Option(True),
    write_equity_csv: bool = typer.Option(True),
) -> None:
    summary = _execute_backtest(
        strategy_name=strategy,
        symbol=symbol,
        timeframe=timeframe,
        start=start,
        end=end,
        param_items=param,
        refresh_data=refresh_data,
        initial_capital=initial_capital,
        size_fraction=size_fraction,
        spread=spread,
        commission_per_unit=commission_per_unit,
        slippage=slippage,
        split=split,
        include_fragility=True,
        write_trades_csv=write_trades_csv,
        write_equity_csv=write_equity_csv,
    )
    typer.echo(json_dumps(summary))


@app.command("run-robustness")
def run_robustness(
    strategy: str = typer.Option(..., "--strategy"),
    symbol: str = typer.Option(...),
    timeframe: str = typer.Option(...),
    start: str = typer.Option(...),
    end: str = typer.Option(...),
    param: list[str] = typer.Option([], "--param"),
    refresh_data: bool = typer.Option(False, "--refresh-data"),
    initial_capital: float = typer.Option(10_000.0),
    size_fraction: float = typer.Option(0.10),
    spread: float = typer.Option(0.0),
    commission_per_unit: float = typer.Option(0.0),
    slippage: float = typer.Option(0.0),
) -> None:
    summary = _execute_backtest(
        strategy_name=strategy,
        symbol=symbol,
        timeframe=timeframe,
        start=start,
        end=end,
        param_items=param,
        refresh_data=refresh_data,
        initial_capital=initial_capital,
        size_fraction=size_fraction,
        spread=spread,
        commission_per_unit=commission_per_unit,
        slippage=slippage,
        split=None,
        include_fragility=True,
        write_trades_csv=False,
        write_equity_csv=False,
    )
    typer.echo(json_dumps(summary["robustness"]))


@app.command("run-walkforward")
def run_walkforward_cli(
    strategy: str = typer.Option(..., "--strategy"),
    symbol: str = typer.Option(...),
    timeframe: str = typer.Option(...),
    start: str = typer.Option(...),
    end: str = typer.Option(...),
    param: list[str] = typer.Option([], "--param"),
    refresh_data: bool = typer.Option(False, "--refresh-data"),
    initial_capital: float = typer.Option(10_000.0),
    size_fraction: float = typer.Option(0.10),
    spread: float = typer.Option(0.0),
    commission_per_unit: float = typer.Option(0.0),
    slippage: float = typer.Option(0.0),
    train_bars: int = typer.Option(..., "--train-bars"),
    validation_bars: int = typer.Option(..., "--validation-bars"),
    test_bars: int = typer.Option(..., "--test-bars"),
    step_bars: int = typer.Option(..., "--step-bars"),
    min_trade_count_per_partition: int = typer.Option(10, "--min-trade-count-per-partition"),
) -> None:
    summary = _execute_walkforward(
        strategy_name=strategy,
        symbol=symbol,
        timeframe=timeframe,
        start=start,
        end=end,
        param_items=param,
        refresh_data=refresh_data,
        initial_capital=initial_capital,
        size_fraction=size_fraction,
        spread=spread,
        commission_per_unit=commission_per_unit,
        slippage=slippage,
        train_bars=train_bars,
        validation_bars=validation_bars,
        test_bars=test_bars,
        step_bars=step_bars,
        min_trade_count_per_partition=min_trade_count_per_partition,
    )
    typer.echo(json_dumps(summary))


@app.command("diagnose")
def diagnose(summary: str = typer.Option(..., "--summary")) -> None:
    payload = read_json(Path(summary))
    if "diagnosis_details" in payload:
        typer.echo(json_dumps(payload["diagnosis_details"]))
        return
    diagnosis = build_diagnosis(
        metrics=payload["metrics"],
        complexity=payload["complexity"],
        robustness=payload.get("robustness"),
        dataset=payload.get("dataset"),
    )
    typer.echo(json_dumps(diagnosis))


def _execute_backtest(
    strategy_name: str,
    symbol: str,
    timeframe: str,
    start: str,
    end: str,
    param_items: list[str],
    refresh_data: bool,
    initial_capital: float,
    size_fraction: float,
    spread: float,
    commission_per_unit: float,
    slippage: float,
    split: str | None,
    include_fragility: bool,
    write_trades_csv: bool,
    write_equity_csv: bool,
) -> dict[str, Any]:
    ensure_project_dirs()
    registry = StrategyRegistry()
    strategy = registry.get(strategy_name)
    parameters = strategy.resolve_parameters(_parse_params(param_items))
    config = _run_config(
        strategy_name=strategy_name,
        symbol=symbol,
        timeframe=timeframe,
        start=start,
        end=end,
        params=parameters,
        initial_capital=initial_capital,
        size_fraction=size_fraction,
        spread=spread,
        commission_per_unit=commission_per_unit,
        slippage=slippage,
        split=split,
        write_trades_csv=write_trades_csv,
        write_equity_csv=write_equity_csv,
    )

    service = MarketDataService(cache=ParquetDataCache(), mt5_client=MT5Client())
    cached = service.fetch_or_load(config.dataset, force_refresh=refresh_data)
    engine = BarBacktestEngine()
    result = engine.run(
        cached.data,
        strategy=strategy,
        parameters=parameters,
        execution=config.execution,
        timeframe=timeframe,
    )
    metrics = evaluate_backtest(result=result, timeframe=timeframe, split=config.split)
    complexity = structural_complexity_report(strategy.complexity(parameters))
    fragility = (
        assess_fragility(
            data=cached.data,
            strategy=strategy,
            parameters=parameters,
            execution=config.execution,
            timeframe=timeframe,
        )
        if include_fragility
        else None
    )
    robustness = {
        "fragility_score": 0.0 if fragility is None else fragility.score,
        "baseline_quality": 0.0 if fragility is None else fragility.baseline_quality,
        "summary_judgment": "not_assessed" if fragility is None else fragility.summary_judgment,
        "assessment_confidence": "low" if fragility is None else fragility.assessment_confidence,
        "variants_tested": 0 if fragility is None else fragility.variants_tested,
        "parameter_sensitivity": [] if fragility is None else fragility.parameter_sensitivity,
        "tested_offsets": [] if fragility is None else fragility.tested_offsets,
        "baseline_metrics": {} if fragility is None else fragility.baseline_metrics,
        "stable_parameter_count": 0 if fragility is None else fragility.stable_parameter_count,
        "mixed_parameter_count": 0 if fragility is None else fragility.mixed_parameter_count,
        "fragile_parameter_count": 0 if fragility is None else fragility.fragile_parameter_count,
    }
    dataset_summary = {
        "symbol": config.dataset.symbol,
        "timeframe": config.dataset.timeframe,
        "start": config.dataset.start,
        "end": config.dataset.end,
        "source": cached.metadata.get("source"),
        "data_kind": cached.metadata.get("data_kind"),
        "rows": cached.metadata.get("rows", len(cached.data)),
        "cache_parquet_path": str(cached.parquet_path),
        "cache_metadata_path": str(cached.metadata_path),
        "quality": result.execution_stats.get("data_quality", {"bar_count": len(cached.data)}),
    }
    diagnosis = build_diagnosis(metrics=metrics, complexity=complexity, robustness=robustness, dataset=dataset_summary)
    execution_summary = {
        **execution_model_summary(config.execution),
        "engine_stats": result.execution_stats,
    }
    run_id = make_run_id()
    run_dir = ensure_project_dirs().experiment_runs / run_id
    initial_summary = summary_contract(
        run_id=run_id,
        strategy_name=config.strategy_name,
        dataset=dataset_summary,
        execution=execution_summary,
        parameters=config.parameters,
        metrics=metrics,
        complexity=complexity,
        robustness=robustness,
        diagnosis=diagnosis,
        artifacts={},
    )
    artifact_paths = write_run_artifacts(run_dir=run_dir, config=config, result=result, summary=initial_summary, fragility=fragility)
    final_summary = summary_contract(
        run_id=run_id,
        strategy_name=config.strategy_name,
        dataset=dataset_summary,
        execution=execution_summary,
        parameters=config.parameters,
        metrics=metrics,
        complexity=complexity,
        robustness=robustness,
        diagnosis=diagnosis,
        artifacts=stringify_artifact_paths(artifact_paths),
    )
    write_run_artifacts(run_dir=run_dir, config=config, result=result, summary=final_summary, fragility=fragility)
    return final_summary


def _execute_walkforward(
    strategy_name: str,
    symbol: str,
    timeframe: str,
    start: str,
    end: str,
    param_items: list[str],
    refresh_data: bool,
    initial_capital: float,
    size_fraction: float,
    spread: float,
    commission_per_unit: float,
    slippage: float,
    train_bars: int,
    validation_bars: int,
    test_bars: int,
    step_bars: int,
    min_trade_count_per_partition: int,
) -> dict[str, Any]:
    ensure_project_dirs()
    registry = StrategyRegistry()
    strategy = registry.get(strategy_name)
    parameters = strategy.resolve_parameters(_parse_params(param_items))
    dataset = DatasetConfig(symbol=symbol, timeframe=timeframe, start=start, end=end).validated()
    execution = ExecutionConfig(
        initial_capital=initial_capital,
        size_fraction=size_fraction,
        spread=spread,
        commission_per_unit=commission_per_unit,
        slippage=slippage,
    ).validated()
    service = MarketDataService(cache=ParquetDataCache(), mt5_client=MT5Client())
    cached = service.fetch_or_load(dataset, force_refresh=refresh_data)
    walkforward = run_walkforward(
        data=cached.data,
        strategy=strategy,
        parameters=parameters,
        execution=execution,
        timeframe=timeframe,
        config=WalkForwardConfig(
            train_bars=train_bars,
            validation_bars=validation_bars,
            test_bars=test_bars,
            step_bars=step_bars,
            min_trade_count_per_partition=min_trade_count_per_partition,
        ),
    )
    complexity = structural_complexity_report(strategy.complexity(parameters))
    dataset_summary = {
        "symbol": dataset.symbol,
        "timeframe": dataset.timeframe,
        "start": dataset.start,
        "end": dataset.end,
        "source": cached.metadata.get("source"),
        "data_kind": cached.metadata.get("data_kind"),
        "rows": cached.metadata.get("rows", len(cached.data)),
        "cache_parquet_path": str(cached.parquet_path),
        "cache_metadata_path": str(cached.metadata_path),
        "quality": summarize_data_quality(cached.data, timeframe),
    }
    diagnosis = build_walkforward_diagnosis(
        aggregated_metrics=walkforward.aggregated_metrics,
        windows=walkforward.windows,
        walkforward_config=walkforward.config,
    )
    execution_summary = execution_model_summary(execution)
    run_id = make_run_id(prefix="walkforward")
    run_dir = ensure_project_dirs().experiment_runs / run_id
    initial_summary = walkforward_summary_contract(
        run_id=run_id,
        strategy_name=strategy.name,
        dataset=dataset_summary,
        walkforward_config=walkforward.config,
        execution=execution_summary,
        parameters=parameters,
        complexity=complexity,
        aggregated_metrics=walkforward.aggregated_metrics,
        windows=walkforward.windows,
        diagnosis=diagnosis,
        artifacts={},
    )
    artifact_paths = write_walkforward_artifacts(run_dir=run_dir, summary=initial_summary, windows=walkforward.windows)
    final_summary = walkforward_summary_contract(
        run_id=run_id,
        strategy_name=strategy.name,
        dataset=dataset_summary,
        walkforward_config=walkforward.config,
        execution=execution_summary,
        parameters=parameters,
        complexity=complexity,
        aggregated_metrics=walkforward.aggregated_metrics,
        windows=walkforward.windows,
        diagnosis=diagnosis,
        artifacts=stringify_artifact_paths(artifact_paths),
    )
    write_walkforward_artifacts(run_dir=run_dir, summary=final_summary, windows=walkforward.windows)
    return final_summary
