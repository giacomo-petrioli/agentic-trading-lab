from __future__ import annotations

from pathlib import Path
from typing import Any


def summary_contract(
    run_id: str,
    strategy_name: str,
    dataset: dict[str, Any],
    execution: dict[str, Any],
    parameters: dict[str, Any],
    metrics: dict[str, Any],
    complexity: dict[str, Any],
    robustness: dict[str, Any],
    diagnosis: dict[str, Any],
    artifacts: dict[str, str | None],
) -> dict[str, Any]:
    return {
        "schema_version": "0.2.0",
        "run_id": run_id,
        "strategy_name": strategy_name,
        "dataset": dataset,
        "execution": execution,
        "parameters": parameters,
        "metrics": metrics,
        "complexity": complexity,
        "robustness": robustness,
        "diagnosis": diagnosis["messages"],
        "diagnosis_details": diagnosis,
        "artifacts": artifacts,
    }


def walkforward_summary_contract(
    run_id: str,
    strategy_name: str,
    dataset: dict[str, Any],
    walkforward_config: dict[str, Any],
    execution: dict[str, Any],
    parameters: dict[str, Any],
    complexity: dict[str, Any],
    aggregated_metrics: dict[str, Any],
    windows: list[dict[str, Any]],
    diagnosis: dict[str, Any],
    artifacts: dict[str, str | None],
) -> dict[str, Any]:
    return {
        "schema_version": "0.2.0",
        "analysis_type": "walkforward",
        "run_id": run_id,
        "strategy_name": strategy_name,
        "dataset": dataset,
        "walkforward_config": walkforward_config,
        "execution": execution,
        "parameters": parameters,
        "complexity": complexity,
        "aggregated_metrics": aggregated_metrics,
        "windows": windows,
        "diagnosis": diagnosis["messages"],
        "diagnosis_details": diagnosis,
        "artifacts": artifacts,
    }


def walkforward_windows_contract(
    run_id: str,
    strategy_name: str,
    dataset: dict[str, Any],
    walkforward_config: dict[str, Any],
    execution: dict[str, Any],
    windows: list[dict[str, Any]],
    artifacts: dict[str, str | None],
) -> dict[str, Any]:
    return {
        "schema_version": "0.2.0",
        "analysis_type": "walkforward",
        "artifact_type": "walkforward_windows",
        "run_id": run_id,
        "strategy_name": strategy_name,
        "dataset": dataset,
        "walkforward_config": walkforward_config,
        "execution": execution,
        "window_count": len(windows),
        "windows": windows,
        "artifacts": artifacts,
    }


def stringify_artifact_paths(artifacts: dict[str, Path | None]) -> dict[str, str | None]:
    return {name: (str(path) if path is not None else None) for name, path in artifacts.items()}
