from __future__ import annotations

from pathlib import Path
from typing import Any

from atl.backtest.engine import BacktestResult
from atl.config.models import RunConfig
from atl.reporting.contracts import walkforward_windows_contract
from atl.robustness.fragility import FragilityResult
from atl.utils.io import write_json


def write_run_artifacts(
    run_dir: Path,
    config: RunConfig,
    result: BacktestResult,
    summary: dict[str, Any],
    fragility: FragilityResult | None = None,
) -> dict[str, Path | None]:
    run_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = run_dir / "manifest.json"
    summary_path = run_dir / "summary.json"
    trades_path = run_dir / "trades.csv" if config.artifacts.write_trades_csv else None
    equity_path = run_dir / "equity.csv" if config.artifacts.write_equity_csv else None
    robustness_path = run_dir / "robustness.json" if fragility is not None else None

    write_json(
        manifest_path,
        {
            "schema_version": summary.get("schema_version"),
            "run_id": summary.get("run_id"),
            "strategy_name": config.strategy_name,
            "dataset": summary.get("dataset"),
            "parameters": config.parameters,
            "execution": summary.get("execution"),
            "split": config.to_dict()["split"],
            "artifacts": summary.get("artifacts", {}),
        },
    )
    write_json(summary_path, summary)

    if trades_path is not None:
        result.trades.to_csv(trades_path, index=False)
    if equity_path is not None:
        result.equity_curve.to_csv(equity_path, index=False)
    if robustness_path is not None:
        write_json(robustness_path, fragility.to_dict())

    return {
        "manifest": manifest_path,
        "summary_json": summary_path,
        "trades_csv": trades_path,
        "equity_csv": equity_path,
        "robustness_json": robustness_path,
    }


def write_walkforward_artifacts(
    run_dir: Path,
    summary: dict[str, Any],
    windows: list[dict[str, Any]],
) -> dict[str, Path]:
    run_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = run_dir / "manifest.json"
    summary_path = run_dir / "walkforward_summary.json"
    windows_path = run_dir / "walkforward_windows.json"

    write_json(
        manifest_path,
        {
            "schema_version": summary.get("schema_version"),
            "analysis_type": "walkforward",
            "run_id": summary.get("run_id"),
            "strategy_name": summary.get("strategy_name"),
            "dataset": summary.get("dataset"),
            "walkforward_config": summary.get("walkforward_config"),
            "execution": summary.get("execution"),
            "parameters": summary.get("parameters"),
            "artifacts": summary.get("artifacts", {}),
        },
    )
    write_json(summary_path, summary)
    write_json(
        windows_path,
        walkforward_windows_contract(
            run_id=summary.get("run_id"),
            strategy_name=summary.get("strategy_name"),
            dataset=summary.get("dataset"),
            walkforward_config=summary.get("walkforward_config"),
            execution=summary.get("execution"),
            windows=windows,
            artifacts=summary.get("artifacts", {}),
        ),
    )

    return {
        "manifest": manifest_path,
        "walkforward_summary_json": summary_path,
        "walkforward_windows_json": windows_path,
    }
