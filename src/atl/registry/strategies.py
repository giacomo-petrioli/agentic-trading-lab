from __future__ import annotations

from atl.strategies.base import BaseStrategy
from atl.strategies.examples import BreakoutSessionStrategy, RsiPullbackStrategy, SmaRsiTrendStrategy


class StrategyRegistry:
    def __init__(self) -> None:
        self._strategies: dict[str, BaseStrategy] = {
            strategy.name: strategy
            for strategy in (
                SmaRsiTrendStrategy(),
                BreakoutSessionStrategy(),
                RsiPullbackStrategy(),
            )
        }

    def get(self, name: str) -> BaseStrategy:
        try:
            return self._strategies[name]
        except KeyError as exc:
            available = ", ".join(sorted(self._strategies))
            raise KeyError(f"Unknown strategy '{name}'. Available: {available}") from exc

    def names(self) -> list[str]:
        return sorted(self._strategies)
