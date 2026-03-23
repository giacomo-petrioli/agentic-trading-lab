from __future__ import annotations

import pandas as pd

from atl.features.indicators import atr, rolling_breakout_high, rolling_breakout_low, rsi, session_mask, sma
from atl.strategies.base import BaseStrategy, ParameterSpec, StrategyComplexity
from atl.strategies.primitives import boolean_filter, crossover_down, crossover_up


def _signal_frame(index: pd.Index) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "entry_long": False,
            "entry_short": False,
            "exit_long": False,
            "exit_short": False,
            "stop_distance": pd.NA,
            "take_profit_distance": pd.NA,
        },
        index=index,
    )


def _finalize_signal_frame(frame: pd.DataFrame) -> pd.DataFrame:
    for column in ("entry_long", "entry_short", "exit_long", "exit_short"):
        frame[column] = frame[column].fillna(False).astype(bool)
    frame["stop_distance"] = pd.to_numeric(frame["stop_distance"], errors="coerce")
    frame["take_profit_distance"] = pd.to_numeric(frame["take_profit_distance"], errors="coerce")
    return frame


class SmaRsiTrendStrategy(BaseStrategy):
    name = "sma_rsi_trend"
    description = "Trend-following MA crossover filtered by RSI and session, with ATR stops."
    parameter_specs = (
        ParameterSpec("fast_period", 20, step=2, min_value=5, max_value=100),
        ParameterSpec("slow_period", 50, step=5, min_value=10, max_value=300),
        ParameterSpec("rsi_period", 14, step=1, min_value=5, max_value=50),
        ParameterSpec("rsi_long_threshold", 55, step=2, min_value=40, max_value=80),
        ParameterSpec("rsi_short_threshold", 45, step=2, min_value=20, max_value=60),
        ParameterSpec("atr_period", 14, step=1, min_value=5, max_value=100),
        ParameterSpec("atr_multiplier", 2.0, step=0.25, min_value=0.5, max_value=10.0),
        ParameterSpec("reward_multiple", 2.0, step=0.25, min_value=0.5, max_value=10.0),
        ParameterSpec("session_start_hour", 6, step=1, min_value=0, max_value=23),
        ParameterSpec("session_end_hour", 20, step=1, min_value=0, max_value=23),
    )

    def generate_signals(self, data: pd.DataFrame, params: dict[str, object]) -> pd.DataFrame:
        frame = _signal_frame(data.index)
        fast = sma(data["close"], int(params["fast_period"]))
        slow = sma(data["close"], int(params["slow_period"]))
        rsi_value = rsi(data["close"], int(params["rsi_period"]))
        atr_value = atr(data, int(params["atr_period"]))
        session = session_mask(data["timestamp"], int(params["session_start_hour"]), int(params["session_end_hour"]))

        frame["entry_long"] = boolean_filter(
            crossover_up(fast, slow),
            rsi_value > float(params["rsi_long_threshold"]),
            session,
        )
        frame["entry_short"] = boolean_filter(
            crossover_down(fast, slow),
            rsi_value < float(params["rsi_short_threshold"]),
            session,
        )
        frame["exit_long"] = crossover_down(fast, slow)
        frame["exit_short"] = crossover_up(fast, slow)
        frame["stop_distance"] = atr_value * float(params["atr_multiplier"])
        frame["take_profit_distance"] = frame["stop_distance"] * float(params["reward_multiple"])
        return _finalize_signal_frame(frame)

    def complexity(self, params: dict[str, object]) -> StrategyComplexity:
        return StrategyComplexity(
            indicator_count=3,
            entry_condition_count=6,
            exit_condition_count=2,
            tunable_parameter_count=10,
            filter_count=2,
            gate_depth=2,
            special_case_count=0,
        )


class BreakoutSessionStrategy(BaseStrategy):
    name = "breakout_session"
    description = "Donchian-style breakout strategy with session gating and ATR risk controls."
    parameter_specs = (
        ParameterSpec("lookback", 30, step=2, min_value=5, max_value=250),
        ParameterSpec("atr_period", 14, step=1, min_value=5, max_value=100),
        ParameterSpec("atr_multiplier", 2.5, step=0.25, min_value=0.5, max_value=10.0),
        ParameterSpec("reward_multiple", 2.5, step=0.25, min_value=0.5, max_value=10.0),
        ParameterSpec("confirmation_period", 10, step=1, min_value=2, max_value=100),
        ParameterSpec("session_start_hour", 7, step=1, min_value=0, max_value=23),
        ParameterSpec("session_end_hour", 18, step=1, min_value=0, max_value=23),
    )

    def generate_signals(self, data: pd.DataFrame, params: dict[str, object]) -> pd.DataFrame:
        frame = _signal_frame(data.index)
        lookback_high = rolling_breakout_high(data["high"], int(params["lookback"]))
        lookback_low = rolling_breakout_low(data["low"], int(params["lookback"]))
        confirm_ma = sma(data["close"], int(params["confirmation_period"]))
        atr_value = atr(data, int(params["atr_period"]))
        session = session_mask(data["timestamp"], int(params["session_start_hour"]), int(params["session_end_hour"]))

        frame["entry_long"] = boolean_filter(data["close"] > lookback_high, data["close"] > confirm_ma, session)
        frame["entry_short"] = boolean_filter(data["close"] < lookback_low, data["close"] < confirm_ma, session)
        frame["exit_long"] = data["close"] < confirm_ma
        frame["exit_short"] = data["close"] > confirm_ma
        frame["stop_distance"] = atr_value * float(params["atr_multiplier"])
        frame["take_profit_distance"] = frame["stop_distance"] * float(params["reward_multiple"])
        return _finalize_signal_frame(frame)

    def complexity(self, params: dict[str, object]) -> StrategyComplexity:
        return StrategyComplexity(
            indicator_count=3,
            entry_condition_count=6,
            exit_condition_count=2,
            tunable_parameter_count=7,
            filter_count=2,
            gate_depth=2,
            special_case_count=0,
        )


class RsiPullbackStrategy(BaseStrategy):
    name = "rsi_pullback"
    description = "Pullback strategy using slow trend filter, RSI mean reversion, and ATR stops."
    parameter_specs = (
        ParameterSpec("trend_period", 100, step=5, min_value=20, max_value=400),
        ParameterSpec("rsi_period", 14, step=1, min_value=5, max_value=50),
        ParameterSpec("rsi_oversold", 30, step=2, min_value=5, max_value=45),
        ParameterSpec("rsi_overbought", 70, step=2, min_value=55, max_value=95),
        ParameterSpec("rsi_exit_level", 50, step=2, min_value=30, max_value=70),
        ParameterSpec("atr_period", 14, step=1, min_value=5, max_value=100),
        ParameterSpec("atr_multiplier", 1.8, step=0.25, min_value=0.5, max_value=10.0),
        ParameterSpec("reward_multiple", 1.5, step=0.25, min_value=0.5, max_value=10.0),
    )

    def generate_signals(self, data: pd.DataFrame, params: dict[str, object]) -> pd.DataFrame:
        frame = _signal_frame(data.index)
        trend = sma(data["close"], int(params["trend_period"]))
        rsi_value = rsi(data["close"], int(params["rsi_period"]))
        atr_value = atr(data, int(params["atr_period"]))

        uptrend = data["close"] > trend
        downtrend = data["close"] < trend

        frame["entry_long"] = boolean_filter(uptrend, rsi_value < float(params["rsi_oversold"]))
        frame["entry_short"] = boolean_filter(downtrend, rsi_value > float(params["rsi_overbought"]))
        frame["exit_long"] = rsi_value >= float(params["rsi_exit_level"])
        frame["exit_short"] = rsi_value <= 100 - float(params["rsi_exit_level"])
        frame["stop_distance"] = atr_value * float(params["atr_multiplier"])
        frame["take_profit_distance"] = frame["stop_distance"] * float(params["reward_multiple"])
        return _finalize_signal_frame(frame)

    def complexity(self, params: dict[str, object]) -> StrategyComplexity:
        return StrategyComplexity(
            indicator_count=3,
            entry_condition_count=4,
            exit_condition_count=2,
            tunable_parameter_count=8,
            filter_count=1,
            gate_depth=1,
            special_case_count=1,
        )
