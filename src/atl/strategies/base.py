from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import pandas as pd


@dataclass(frozen=True)
class ParameterSpec:
    name: str
    default: Any
    step: float | int | None = None
    min_value: float | int | None = None
    max_value: float | int | None = None
    tunable: bool = True


@dataclass(frozen=True)
class StrategyComplexity:
    indicator_count: int
    entry_condition_count: int
    exit_condition_count: int
    tunable_parameter_count: int
    filter_count: int
    gate_depth: int = 1
    special_case_count: int = 0

    @property
    def condition_count(self) -> int:
        return self.entry_condition_count + self.exit_condition_count


class BaseStrategy(ABC):
    name: str
    description: str
    parameter_specs: tuple[ParameterSpec, ...]

    def default_parameters(self) -> dict[str, Any]:
        return {spec.name: spec.default for spec in self.parameter_specs}

    def resolve_parameters(self, overrides: dict[str, Any] | None = None) -> dict[str, Any]:
        params = self.default_parameters()
        if overrides:
            unknown = set(overrides).difference(params)
            if unknown:
                raise ValueError(f"Unknown parameters for strategy '{self.name}': {sorted(unknown)}")
            params.update(overrides)

        for spec in self.parameter_specs:
            value = params[spec.name]
            if spec.min_value is not None and value < spec.min_value:
                raise ValueError(f"Parameter '{spec.name}' must be >= {spec.min_value}")
            if spec.max_value is not None and value > spec.max_value:
                raise ValueError(f"Parameter '{spec.name}' must be <= {spec.max_value}")
        return params

    def perturbation_variants(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        variants: list[dict[str, Any]] = []
        seen: set[tuple[tuple[str, Any], ...]] = set()
        for spec in self.parameter_specs:
            if not spec.tunable or spec.step in (None, 0):
                continue
            for delta in (-spec.step, spec.step):
                candidate = dict(params)
                candidate[spec.name] = candidate[spec.name] + delta
                if spec.min_value is not None:
                    candidate[spec.name] = max(spec.min_value, candidate[spec.name])
                if spec.max_value is not None:
                    candidate[spec.name] = min(spec.max_value, candidate[spec.name])
                key = tuple(sorted(candidate.items()))
                if candidate != params and key not in seen:
                    seen.add(key)
                    variants.append(candidate)
        return variants

    @abstractmethod
    def generate_signals(self, data: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
        raise NotImplementedError

    @abstractmethod
    def complexity(self, params: dict[str, Any]) -> StrategyComplexity:
        raise NotImplementedError
