from __future__ import annotations

from typing import Any

from atl.diagnostics.models import DiagnosisFinding


def build_diagnosis(
    metrics: dict[str, Any],
    complexity: dict[str, Any],
    robustness: dict[str, Any] | None = None,
    dataset: dict[str, Any] | None = None,
) -> dict[str, Any]:
    findings: list[DiagnosisFinding] = []
    profit_factor = metrics.get("profit_factor") or 0.0
    trade_count = metrics.get("trade_count", 0)
    expectancy = metrics.get("expectancy", 0.0)
    return_to_drawdown = metrics.get("return_to_drawdown")
    robustness = robustness or {}
    dataset = dataset or {}

    if trade_count < 30:
        findings.append(
            DiagnosisFinding(
                code="low_trade_count",
                severity="warning",
                message="Trade count is low; the observed edge may not be statistically persuasive yet.",
                evidence={"trade_count": trade_count, "threshold": 30},
            )
        )

    if metrics.get("max_drawdown", 0.0) < -0.25:
        findings.append(
            DiagnosisFinding(
                code="high_drawdown",
                severity="warning",
                message="Drawdown is high relative to typical research-stage robustness targets.",
                evidence={"max_drawdown": metrics.get("max_drawdown")},
            )
        )

    if return_to_drawdown is not None and return_to_drawdown < 1.0:
        findings.append(
            DiagnosisFinding(
                code="weak_return_to_drawdown",
                severity="warning",
                message="Return is low relative to drawdown.",
                evidence={"return_to_drawdown": return_to_drawdown},
            )
        )

    if metrics.get("long_trade_count", 0) == 0 or metrics.get("short_trade_count", 0) == 0:
        findings.append(
            DiagnosisFinding(
                code="side_concentration",
                severity="warning",
                message="Performance is concentrated on one side only; verify regime dependence before trusting the edge.",
                evidence={
                    "long_trade_count": metrics.get("long_trade_count", 0),
                    "short_trade_count": metrics.get("short_trade_count", 0),
                },
            )
        )

    if trade_count >= 5 and (metrics.get("trade_concentration_top_3_share") or 0.0) >= 0.7:
        findings.append(
            DiagnosisFinding(
                code="profit_concentration",
                severity="warning",
                message="A small number of trades account for most positive PnL.",
                evidence={"trade_concentration_top_3_share": metrics.get("trade_concentration_top_3_share")},
            )
        )

    if complexity.get("structural_complexity", 0.0) >= 65 and profit_factor < 1.3:
        findings.append(
            DiagnosisFinding(
                code="complexity_high_for_edge",
                severity="warning",
                message="Strategy appears structurally complex relative to the observed edge.",
                evidence={
                    "structural_complexity": complexity.get("structural_complexity"),
                    "profit_factor": profit_factor,
                },
            )
        )

    fragility_score = robustness.get("fragility_score", complexity.get("fragility_score", 0.0))
    if fragility_score >= 45:
        findings.append(
            DiagnosisFinding(
                code="parameter_fragility",
                severity="warning",
                message="Parameters appear fragile under nearby perturbations.",
                evidence={"fragility_score": fragility_score},
            )
        )

    if robustness.get("fragile_parameter_count", 0) > max(0, robustness.get("stable_parameter_count", 0)):
        findings.append(
            DiagnosisFinding(
                code="narrow_parameter_dependence",
                severity="warning",
                message="More parameters look fragile than stable under nearby perturbations.",
                evidence={
                    "fragile_parameter_count": robustness.get("fragile_parameter_count", 0),
                    "stable_parameter_count": robustness.get("stable_parameter_count", 0),
                },
            )
        )

    if metrics.get("win_rate", 0.0) >= 0.5 and expectancy <= 0:
        findings.append(
            DiagnosisFinding(
                code="weak_expectancy",
                severity="warning",
                message="Win rate is acceptable, but expectancy is weak after costs.",
                evidence={"win_rate": metrics.get("win_rate"), "expectancy": expectancy},
            )
        )

    split_metrics = metrics.get("splits")
    if isinstance(split_metrics, dict):
        train = split_metrics.get("in_sample", {})
        test = split_metrics.get("test", {})
        if train.get("net_return", 0.0) > 0 and test.get("net_return", 0.0) < train.get("net_return", 0.0) * 0.4:
            findings.append(
                DiagnosisFinding(
                    code="out_of_sample_degradation",
                    severity="warning",
                    message="Out-of-sample degradation is high relative to in-sample performance.",
                    evidence={
                        "in_sample_net_return": train.get("net_return"),
                        "test_net_return": test.get("net_return"),
                    },
                )
            )

    if profit_factor < 1.0 and metrics.get("net_profit", 0.0) < 0:
        findings.append(
            DiagnosisFinding(
                code="negative_after_costs",
                severity="critical",
                message="The strategy is losing after costs; review signal quality before adding more filters.",
                evidence={"net_profit": metrics.get("net_profit"), "profit_factor": profit_factor},
            )
        )

    quality = dataset.get("quality", {})
    if quality.get("gap_count", 0) > 0:
        findings.append(
            DiagnosisFinding(
                code="data_gaps_detected",
                severity="info",
                message="The dataset contains missing bar gaps; interpret continuity-sensitive results carefully.",
                evidence={
                    "gap_count": quality.get("gap_count", 0),
                    "missing_bar_estimate": quality.get("missing_bar_estimate", 0),
                    "largest_gap_bars": quality.get("largest_gap_bars"),
                },
            )
        )

    if not findings:
        findings.append(
            DiagnosisFinding(
                code="no_major_flags",
                severity="info",
                message="No major red flags were triggered by the current diagnosis rules.",
                evidence={},
            )
        )

    return {
        "messages": [finding.message for finding in findings],
        "findings": [finding.to_dict() for finding in findings],
    }


def diagnose_summary(
    metrics: dict[str, Any],
    complexity: dict[str, Any],
    robustness: dict[str, Any] | None = None,
    dataset: dict[str, Any] | None = None,
) -> list[str]:
    return build_diagnosis(metrics=metrics, complexity=complexity, robustness=robustness, dataset=dataset)["messages"]


def build_walkforward_diagnosis(
    aggregated_metrics: dict[str, Any],
    windows: list[dict[str, Any]],
    walkforward_config: dict[str, Any],
) -> dict[str, Any]:
    findings: list[DiagnosisFinding] = []
    window_count = aggregated_metrics.get("window_count", 0)
    profitable_pct = aggregated_metrics.get("profitable_test_window_pct", 0.0)
    profitable_sufficient_pct = aggregated_metrics.get("profitable_sufficient_test_window_pct")
    insufficient_count = aggregated_metrics.get("insufficient_test_window_count", 0)
    sufficient_count = aggregated_metrics.get("sufficient_test_window_count", max(window_count - insufficient_count, 0))
    mean_test_return = aggregated_metrics.get("mean_test_return") or 0.0
    median_test_return = aggregated_metrics.get("median_test_return") or 0.0
    mean_train_return = aggregated_metrics.get("mean_train_return") or 0.0
    mean_train_to_test_change = aggregated_metrics.get("mean_train_to_test_return_change") or 0.0
    median_train_to_test_change = aggregated_metrics.get("median_train_to_test_return_change") or 0.0
    test_return_std = aggregated_metrics.get("test_return_std") or 0.0
    concentration = aggregated_metrics.get("test_profit_concentration_top_1_share") or 0.0
    stability = aggregated_metrics.get("stability", {})
    sign_changes = stability.get("test_return_sign_changes", 0)
    positive_train_window_count = stability.get("positive_train_window_count", 0)
    insufficient_test_window_indices = [window["window_index"] for window in windows if not window["test"]["sufficient_trades"]]
    profitable_test_window_indices = [
        window["window_index"] for window in windows if window["test"]["metrics"].get("net_profit", 0.0) > 0
    ]

    if window_count < 3:
        findings.append(
            DiagnosisFinding(
                code="walkforward_too_few_windows",
                severity="warning",
                message="Too few walk-forward windows to infer temporal robustness confidently.",
                evidence={"window_count": window_count, "minimum_recommended": 3},
            )
        )

    if profitable_pct < 0.5:
        findings.append(
            DiagnosisFinding(
                code="walkforward_most_test_windows_unprofitable",
                severity="warning",
                message="Most test windows are not profitable.",
                evidence={
                    "profitable_test_window_pct": profitable_pct,
                    "profitable_test_window_count": aggregated_metrics.get("profitable_test_window_count", 0),
                    "window_count": window_count,
                    "profitable_test_window_indices": profitable_test_window_indices,
                },
            )
        )

    if positive_train_window_count > 0 and mean_train_return > 0 and mean_test_return < mean_train_return * 0.5:
        findings.append(
            DiagnosisFinding(
                code="walkforward_train_test_degradation",
                severity="warning",
                message="Train performance is materially stronger than test performance across windows.",
                evidence={
                    "mean_train_return": mean_train_return,
                    "mean_test_return": mean_test_return,
                    "mean_train_to_test_return_change": mean_train_to_test_change,
                    "median_train_to_test_return_change": median_train_to_test_change,
                    "positive_train_window_count": positive_train_window_count,
                },
            )
        )

    if insufficient_count > 0:
        findings.append(
            DiagnosisFinding(
                code="walkforward_low_trade_windows",
                severity="warning" if insufficient_count >= max(1, window_count // 2) else "info",
                message="Multiple test windows have too few trades for reliable interpretation."
                if insufficient_count >= max(1, window_count // 2)
                else "Some test windows have too few trades for reliable interpretation.",
                evidence={
                    "insufficient_test_window_count": insufficient_count,
                    "sufficient_test_window_count": sufficient_count,
                    "insufficient_test_window_indices": insufficient_test_window_indices,
                    "window_count": window_count,
                    "min_trade_count_per_partition": walkforward_config.get("min_trade_count_per_partition"),
                },
            )
        )

    if test_return_std > max(abs(median_test_return) * 1.5, 0.01):
        findings.append(
            DiagnosisFinding(
                code="walkforward_high_variability",
                severity="warning",
                message="Test returns vary substantially across windows.",
                evidence={
                    "mean_test_return": mean_test_return,
                    "median_test_return": median_test_return,
                    "test_return_std": test_return_std,
                    "best_test_return": aggregated_metrics.get("best_test_return"),
                    "worst_test_return": aggregated_metrics.get("worst_test_return"),
                },
            )
        )

    if concentration >= 0.6:
        findings.append(
            DiagnosisFinding(
                code="walkforward_window_profit_concentration",
                severity="warning",
                message="A small subset of windows contributes most positive test profit.",
                evidence={
                    "test_profit_concentration_top_1_share": concentration,
                    "profitable_test_window_count": aggregated_metrics.get("profitable_test_window_count", 0),
                    "profitable_test_window_indices": profitable_test_window_indices,
                },
            )
        )

    if sign_changes >= max(2, window_count // 2):
        findings.append(
            DiagnosisFinding(
                code="walkforward_temporal_inconsistency",
                severity="warning",
                message="Test performance changes sign frequently across windows.",
                evidence={"test_return_sign_changes": sign_changes, "window_count": window_count},
            )
        )

    if sufficient_count > 0 and profitable_sufficient_pct is not None and profitable_sufficient_pct < 0.5:
        findings.append(
            DiagnosisFinding(
                code="walkforward_sufficient_windows_still_weak",
                severity="warning",
                message="Even test windows with enough trades are mostly not profitable.",
                evidence={
                    "profitable_sufficient_test_window_pct": profitable_sufficient_pct,
                    "profitable_sufficient_test_window_count": aggregated_metrics.get(
                        "profitable_sufficient_test_window_count", 0
                    ),
                    "sufficient_test_window_count": sufficient_count,
                },
            )
        )

    side_stats = aggregated_metrics.get("test_side_consistency", {})
    if side_stats.get("windows_with_long_trades", 0) == 0 or side_stats.get("windows_with_short_trades", 0) == 0:
        findings.append(
            DiagnosisFinding(
                code="walkforward_side_coverage_imbalance",
                severity="info",
                message="Walk-forward windows do not cover both trade directions evenly.",
                evidence=side_stats,
            )
        )

    if not findings:
        findings.append(
            DiagnosisFinding(
                code="walkforward_no_major_flags",
                severity="info",
                message="No major walk-forward robustness flags were triggered.",
                evidence={},
            )
        )

    return {
        "messages": [finding.message for finding in findings],
        "findings": [finding.to_dict() for finding in findings],
    }
