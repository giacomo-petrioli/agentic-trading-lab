from __future__ import annotations

import pandas as pd

from atl.config.models import ExecutionConfig
from atl.robustness.fragility import assess_fragility
from helpers import NarrowWindowStrategy, make_ohlcv_frame


def test_fragility_identifies_narrow_parameter_dependence() -> None:
    data = make_ohlcv_frame(
        timestamps=pd.date_range("2024-01-01", periods=7, freq="5min", tz="UTC"),
        opens=[100.0, 100.0, 100.0, 100.0, 110.0, 90.0, 90.0],
        highs=[100.2, 100.2, 100.2, 100.2, 110.2, 90.2, 90.2],
        lows=[99.8, 99.8, 99.8, 99.8, 109.8, 89.8, 89.8],
        closes=[100.0, 100.0, 100.0, 100.0, 110.0, 90.0, 90.0],
    )

    result = assess_fragility(
        data=data,
        strategy=NarrowWindowStrategy(),
        parameters={"trigger_bar": 2},
        execution=ExecutionConfig(initial_capital=10_000.0, size_fraction=0.10),
        timeframe="M5",
    )

    assert result.score >= 30
    assert result.fragile_parameter_count == 1
    assert result.variants_tested == 3
    assert result.parameter_sensitivity[0]["parameter"] == "trigger_bar"
    assert result.parameter_sensitivity[0]["status"] in {"mixed", "fragile"}
