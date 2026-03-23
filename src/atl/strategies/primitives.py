from __future__ import annotations

import pandas as pd


def crossover_up(left: pd.Series, right: pd.Series) -> pd.Series:
    return (left > right) & (left.shift(1) <= right.shift(1))


def crossover_down(left: pd.Series, right: pd.Series) -> pd.Series:
    return (left < right) & (left.shift(1) >= right.shift(1))


def boolean_filter(*conditions: pd.Series) -> pd.Series:
    result = pd.Series(True, index=conditions[0].index)
    for condition in conditions:
        result &= condition.fillna(False)
    return result
