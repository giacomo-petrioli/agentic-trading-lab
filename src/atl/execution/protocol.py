from __future__ import annotations

from typing import Any

from atl.config.models import ExecutionConfig


def execution_model_summary(config: ExecutionConfig) -> dict[str, Any]:
    return {
        "initial_capital": config.initial_capital,
        "sizing_mode": config.sizing_mode,
        "size_fraction": config.size_fraction,
        "spread": config.spread,
        "commission_per_unit": config.commission_per_unit,
        "slippage": config.slippage,
        "allow_long": config.allow_long,
        "allow_short": config.allow_short,
        "signal_generation": "bar_close",
        "signal_fill": "next_bar_open",
        "signal_exit_fill": "next_bar_open",
        "protective_orders_active_from": "entry_bar_after_open_fill",
        "protective_order_trigger_basis": "bar_ohlc_mid_prices",
        "same_bar_sl_tp_collision": "adverse_first",
        "stop_gap_fill": "adverse_open",
        "take_profit_gap_fill": "target_price",
        "end_of_data_exit": "final_bar_close",
        "missing_bar_policy": "allowed_but_reported",
        "malformed_data_policy": "raise",
        "single_position_only": True,
        "partial_fills_supported": False,
    }
