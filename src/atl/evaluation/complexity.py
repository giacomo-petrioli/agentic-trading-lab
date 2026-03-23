from __future__ import annotations

from typing import Any

from atl.strategies.base import StrategyComplexity


def structural_complexity_score(profile: StrategyComplexity) -> float:
    score = (
        profile.indicator_count * 10
        + profile.entry_condition_count * 4
        + profile.exit_condition_count * 2
        + profile.tunable_parameter_count * 7
        + profile.filter_count * 8
        + max(profile.gate_depth - 1, 0) * 8
        + profile.special_case_count * 10
    )
    return float(min(100, score))


def structural_complexity_report(profile: StrategyComplexity) -> dict[str, Any]:
    score = structural_complexity_score(profile)
    if score >= 75:
        judgment = "high"
    elif score >= 45:
        judgment = "moderate"
    else:
        judgment = "low"
    return {
        "structural_complexity": score,
        "judgment": judgment,
        "components": {
            "indicator_count": profile.indicator_count,
            "entry_condition_count": profile.entry_condition_count,
            "exit_condition_count": profile.exit_condition_count,
            "condition_count": profile.condition_count,
            "tunable_parameter_count": profile.tunable_parameter_count,
            "filter_count": profile.filter_count,
            "gate_depth": profile.gate_depth,
            "special_case_count": profile.special_case_count,
        },
    }
