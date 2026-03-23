from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd

from atl.backtest.engine import BarBacktestEngine
from atl.config.models import ExecutionConfig
from atl.evaluation.metrics import evaluate_backtest
from atl.strategies.base import BaseStrategy, ParameterSpec


@dataclass
class FragilityResult:
    score: float
    baseline_quality: float
    summary_judgment: str
    assessment_confidence: str
    variants_tested: int
    stable_parameter_count: int
    mixed_parameter_count: int
    fragile_parameter_count: int
    tested_offsets: list[int]
    parameter_sensitivity: list[dict[str, Any]]
    baseline_metrics: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "fragility_score": self.score,
            "baseline_quality": self.baseline_quality,
            "summary_judgment": self.summary_judgment,
            "assessment_confidence": self.assessment_confidence,
            "variants_tested": self.variants_tested,
            "stable_parameter_count": self.stable_parameter_count,
            "mixed_parameter_count": self.mixed_parameter_count,
            "fragile_parameter_count": self.fragile_parameter_count,
            "tested_offsets": self.tested_offsets,
            "baseline_metrics": self.baseline_metrics,
            "parameter_sensitivity": self.parameter_sensitivity,
        }


def assess_fragility(
    data: pd.DataFrame,
    strategy: BaseStrategy,
    parameters: dict[str, Any],
    execution: ExecutionConfig,
    timeframe: str,
) -> FragilityResult:
    engine = BarBacktestEngine()
    baseline_result = engine.run(data=data, strategy=strategy, parameters=parameters, execution=execution, timeframe=timeframe)
    baseline_metrics = evaluate_backtest(baseline_result, timeframe=timeframe)
    baseline_quality = _quality_score(baseline_metrics)

    offsets = [-2, -1, 1, 2]
    parameter_reports: list[dict[str, Any]] = []
    total_variants = 0

    for spec in strategy.parameter_specs:
        if not _is_perturbable(spec):
            continue
        variants = _parameter_variants(spec, parameters, offsets)
        if not variants:
            continue

        sample_outputs: list[dict[str, Any]] = []
        degradations: list[float] = []
        collapses = 0
        scale = max(abs(baseline_quality), 0.05)
        baseline_trade_count = baseline_metrics["trade_count"]
        baseline_profit_factor = baseline_metrics.get("profit_factor") or 0.0

        for offset, candidate in variants:
            result = engine.run(data=data, strategy=strategy, parameters=candidate, execution=execution, timeframe=timeframe)
            metrics = evaluate_backtest(result, timeframe=timeframe)
            quality = _quality_score(metrics)
            relative_quality = quality / scale
            degradation = max(0.0, (baseline_quality - quality) / scale)
            collapse = _is_collapse(
                baseline_metrics=baseline_metrics,
                variant_metrics=metrics,
                baseline_profit_factor=baseline_profit_factor,
                baseline_trade_count=baseline_trade_count,
            )
            if collapse:
                collapses += 1
            degradations.append(min(2.0, degradation))
            sample_outputs.append(
                {
                    "offset_steps": offset,
                    "value": candidate[spec.name],
                    "quality": quality,
                    "relative_quality": relative_quality,
                    "net_return": metrics["net_return"],
                    "profit_factor": metrics["profit_factor"],
                    "max_drawdown": metrics["max_drawdown"],
                    "trade_count": metrics["trade_count"],
                    "collapse": collapse,
                }
            )

        total_variants += len(sample_outputs)
        parameter_score = _parameter_fragility_score(degradations=degradations, collapse_ratio=collapses / len(sample_outputs))
        status = _parameter_status(parameter_score)
        parameter_reports.append(
            {
                "parameter": spec.name,
                "baseline_value": parameters[spec.name],
                "variants_tested": len(sample_outputs),
                "mean_degradation": float(sum(degradations) / len(degradations)),
                "worst_degradation": float(max(degradations)),
                "collapse_ratio": float(collapses / len(sample_outputs)),
                "parameter_fragility_score": parameter_score,
                "status": status,
                "samples": sample_outputs,
            }
        )

    if not parameter_reports:
        return FragilityResult(
            score=0.0,
            baseline_quality=baseline_quality,
            summary_judgment="not_assessed",
            assessment_confidence="low",
            variants_tested=0,
            stable_parameter_count=0,
            mixed_parameter_count=0,
            fragile_parameter_count=0,
            tested_offsets=offsets,
            parameter_sensitivity=[],
            baseline_metrics=_baseline_metrics_snapshot(baseline_metrics),
        )

    stable_count = sum(report["status"] == "stable" for report in parameter_reports)
    mixed_count = sum(report["status"] == "mixed" for report in parameter_reports)
    fragile_count = sum(report["status"] == "fragile" for report in parameter_reports)
    overall_score = float(sum(report["parameter_fragility_score"] for report in parameter_reports) / len(parameter_reports))

    return FragilityResult(
        score=overall_score,
        baseline_quality=float(baseline_quality),
        summary_judgment=_overall_judgment(overall_score),
        assessment_confidence=_assessment_confidence(baseline_metrics),
        variants_tested=total_variants,
        stable_parameter_count=stable_count,
        mixed_parameter_count=mixed_count,
        fragile_parameter_count=fragile_count,
        tested_offsets=offsets,
        parameter_sensitivity=parameter_reports,
        baseline_metrics=_baseline_metrics_snapshot(baseline_metrics),
    )


def _is_perturbable(spec: ParameterSpec) -> bool:
    return bool(spec.tunable and spec.step not in (None, 0) and isinstance(spec.default, (int, float)))


def _parameter_variants(
    spec: ParameterSpec,
    parameters: dict[str, Any],
    offsets: list[int],
) -> list[tuple[int, dict[str, Any]]]:
    variants: list[tuple[int, dict[str, Any]]] = []
    seen: set[Any] = {parameters[spec.name]}
    base_value = parameters[spec.name]
    for offset in offsets:
        candidate_value = base_value + (spec.step * offset)
        if spec.min_value is not None:
            candidate_value = max(spec.min_value, candidate_value)
        if spec.max_value is not None:
            candidate_value = min(spec.max_value, candidate_value)
        if candidate_value in seen:
            continue
        seen.add(candidate_value)
        candidate = dict(parameters)
        candidate[spec.name] = int(candidate_value) if isinstance(base_value, int) and not isinstance(base_value, bool) else candidate_value
        variants.append((offset, candidate))
    return variants


def _quality_score(metrics: dict[str, Any]) -> float:
    profit_factor = min(metrics.get("profit_factor") or 0.0, 3.0)
    sharpe = max(min(metrics.get("sharpe", 0.0), 3.0), -3.0)
    trade_count = min(metrics.get("trade_count", 0), 100)
    return float(
        metrics.get("net_return", 0.0)
        - abs(metrics.get("max_drawdown", 0.0)) * 0.80
        + sharpe * 0.04
        + profit_factor * 0.04
        + (trade_count / 100.0) * 0.05
    )


def _is_collapse(
    baseline_metrics: dict[str, Any],
    variant_metrics: dict[str, Any],
    baseline_profit_factor: float,
    baseline_trade_count: int,
) -> bool:
    if baseline_metrics.get("net_return", 0.0) > 0 and variant_metrics.get("net_return", 0.0) < 0:
        return True
    if baseline_trade_count >= 10 and variant_metrics.get("trade_count", 0) < max(5, int(baseline_trade_count * 0.5)):
        return True
    variant_profit_factor = variant_metrics.get("profit_factor") or 0.0
    if baseline_profit_factor >= 1.2 and variant_profit_factor < baseline_profit_factor * 0.6:
        return True
    return False


def _parameter_fragility_score(degradations: list[float], collapse_ratio: float) -> float:
    mean_degradation = sum(degradations) / len(degradations)
    worst_degradation = max(degradations)
    score = min(1.0, mean_degradation * 0.45 + worst_degradation * 0.35 + collapse_ratio * 0.20)
    return float(score * 100.0)


def _parameter_status(score: float) -> str:
    if score >= 60:
        return "fragile"
    if score >= 30:
        return "mixed"
    return "stable"


def _overall_judgment(score: float) -> str:
    if score >= 60:
        return "fragile"
    if score >= 30:
        return "mixed"
    return "stable"


def _assessment_confidence(baseline_metrics: dict[str, Any]) -> str:
    trade_count = baseline_metrics.get("trade_count", 0)
    if trade_count >= 50:
        return "moderate"
    if trade_count >= 20:
        return "low_to_moderate"
    return "low"


def _baseline_metrics_snapshot(metrics: dict[str, Any]) -> dict[str, Any]:
    return {
        "net_return": metrics.get("net_return"),
        "profit_factor": metrics.get("profit_factor"),
        "max_drawdown": metrics.get("max_drawdown"),
        "trade_count": metrics.get("trade_count"),
        "sharpe": metrics.get("sharpe"),
        "expectancy": metrics.get("expectancy"),
    }
