from __future__ import annotations

from dataclasses import dataclass
from math import isnan
from typing import Any

import pandas as pd

from atl.config.models import ExecutionConfig
from atl.data.quality import summarize_data_quality, validate_backtest_data
from atl.execution.models import PendingEntry, PendingExit, Position, Trade
from atl.strategies.base import BaseStrategy


@dataclass
class BacktestResult:
    strategy_name: str
    parameters: dict[str, Any]
    trades: pd.DataFrame
    equity_curve: pd.DataFrame
    final_equity: float
    initial_capital: float
    execution_stats: dict[str, Any]


class BarBacktestEngine:
    def run(
        self,
        data: pd.DataFrame,
        strategy: BaseStrategy,
        parameters: dict[str, Any],
        execution: ExecutionConfig,
        timeframe: str | None = None,
    ) -> BacktestResult:
        execution = execution.validated()
        frame = data.reset_index(drop=True).copy()
        validate_backtest_data(frame, timeframe=timeframe)
        signals = strategy.generate_signals(frame, parameters).reset_index(drop=True)
        self._validate_signals(signals, len(frame))

        stats = {
            "bar_count": int(len(frame)),
            "entry_signal_conflict_count": 0,
            "suppressed_entry_signal_count": 0,
            "scheduled_signal_exit_count": 0,
            "protective_exit_count": 0,
            "long_entry_count": 0,
            "short_entry_count": 0,
            "ignored_final_bar_entry_signals": 0,
        }
        if timeframe is not None:
            stats["data_quality"] = summarize_data_quality(frame, timeframe)

        balance = float(execution.initial_capital)
        equity_rows: list[dict[str, Any]] = []
        trades: list[Trade] = []
        position: Position | None = None
        pending_entry: PendingEntry | None = None
        pending_exit: PendingExit | None = None

        for i, bar in frame.iterrows():
            if position is not None and pending_exit is not None:
                position, trade, balance = self._close_position(
                    position=position,
                    exit_index=i,
                    exit_time=bar["timestamp"],
                    raw_exit_price=float(bar["open"]),
                    reason=pending_exit.reason,
                    balance=balance,
                    execution=execution,
                )
                trades.append(trade)
                pending_exit = None

            if position is None and pending_entry is not None:
                entry_fill = self._apply_fill_adjustment(
                    raw_price=float(bar["open"]),
                    side=pending_entry.side,
                    is_entry=True,
                    execution=execution,
                )
                quantity = self._size_position(balance=balance, entry_price=entry_fill, execution=execution)
                entry_commission = quantity * execution.commission_per_unit
                balance -= entry_commission
                stop_price, take_profit_price = self._risk_prices(
                    side=pending_entry.side,
                    entry_price=entry_fill,
                    stop_distance=pending_entry.stop_distance,
                    take_profit_distance=pending_entry.take_profit_distance,
                )
                position = Position(
                    side=pending_entry.side,
                    entry_index=i,
                    entry_time=bar["timestamp"].isoformat(),
                    entry_price=entry_fill,
                    quantity=quantity,
                    stop_price=stop_price,
                    take_profit_price=take_profit_price,
                    entry_commission=entry_commission,
                )
                if pending_entry.side == "long":
                    stats["long_entry_count"] += 1
                else:
                    stats["short_entry_count"] += 1
                pending_entry = None

            if position is not None:
                intrabar_reason, raw_intrabar_price = self._resolve_protective_exit(position=position, bar=bar)
                if intrabar_reason is not None and raw_intrabar_price is not None:
                    position, trade, balance = self._close_position(
                        position=position,
                        exit_index=i,
                        exit_time=bar["timestamp"],
                        raw_exit_price=raw_intrabar_price,
                        reason=intrabar_reason,
                        balance=balance,
                        execution=execution,
                    )
                    trades.append(trade)
                    pending_exit = None
                    stats["protective_exit_count"] += 1

            if i == len(frame) - 1 and position is not None:
                position, trade, balance = self._close_position(
                    position=position,
                    exit_index=i,
                    exit_time=bar["timestamp"],
                    raw_exit_price=float(bar["close"]),
                    reason="end_of_data",
                    balance=balance,
                    execution=execution,
                )
                trades.append(trade)
                pending_exit = None

            equity, unrealized_pnl = self._mark_to_market(balance=balance, position=position, close_price=float(bar["close"]), execution=execution)
            equity_rows.append(
                {
                    "timestamp": bar["timestamp"],
                    "equity": equity,
                    "balance": balance,
                    "unrealized_pnl": unrealized_pnl,
                    "position_side": position.side if position is not None else None,
                    "position_quantity": 0.0 if position is None else position.quantity,
                }
            )

            if i == len(frame) - 1:
                signal = signals.iloc[i]
                if bool(signal["entry_long"]) or bool(signal["entry_short"]):
                    stats["ignored_final_bar_entry_signals"] += 1
                continue

            signal = signals.iloc[i]
            if position is None:
                if bool(signal["entry_long"]) and bool(signal["entry_short"]):
                    stats["entry_signal_conflict_count"] += 1
                elif bool(signal["entry_long"]) and execution.allow_long:
                    pending_entry = PendingEntry(
                        side="long",
                        signal_index=i,
                        stop_distance=self._to_float(signal["stop_distance"]),
                        take_profit_distance=self._to_float(signal["take_profit_distance"]),
                    )
                elif bool(signal["entry_short"]) and execution.allow_short:
                    pending_entry = PendingEntry(
                        side="short",
                        signal_index=i,
                        stop_distance=self._to_float(signal["stop_distance"]),
                        take_profit_distance=self._to_float(signal["take_profit_distance"]),
                    )
            else:
                if bool(signal["entry_long"]) or bool(signal["entry_short"]):
                    stats["suppressed_entry_signal_count"] += 1
                if position.side == "long" and bool(signal["exit_long"]):
                    pending_exit = PendingExit(signal_index=i, reason="signal_exit")
                    stats["scheduled_signal_exit_count"] += 1
                elif position.side == "short" and bool(signal["exit_short"]):
                    pending_exit = PendingExit(signal_index=i, reason="signal_exit")
                    stats["scheduled_signal_exit_count"] += 1

        trade_rows = [trade.to_dict() for trade in trades]
        trades_frame = pd.DataFrame(
            trade_rows,
            columns=[
                "side",
                "entry_index",
                "exit_index",
                "entry_time",
                "exit_time",
                "entry_price",
                "exit_price",
                "quantity",
                "gross_pnl",
                "net_pnl",
                "return_pct",
                "bars_held",
                "exit_reason",
                "entry_commission",
                "exit_commission",
            ],
        )
        equity_curve = pd.DataFrame(equity_rows)
        final_equity = float(equity_curve["equity"].iloc[-1]) if not equity_curve.empty else float(execution.initial_capital)
        stats["trade_count"] = int(len(trades_frame))
        return BacktestResult(
            strategy_name=strategy.name,
            parameters=parameters,
            trades=trades_frame,
            equity_curve=equity_curve,
            final_equity=final_equity,
            initial_capital=float(execution.initial_capital),
            execution_stats=stats,
        )

    def _validate_signals(self, signals: pd.DataFrame, expected_length: int) -> None:
        required = ("entry_long", "entry_short", "exit_long", "exit_short", "stop_distance", "take_profit_distance")
        missing = [column for column in required if column not in signals.columns]
        if missing:
            raise ValueError(f"Signal frame is missing required columns: {missing}")
        if len(signals) != expected_length:
            raise ValueError("Signal frame length must match input data length.")

        for column in ("entry_long", "entry_short", "exit_long", "exit_short"):
            values = signals[column].dropna()
            normalized = set(values.tolist())
            if not normalized.issubset({True, False, 0, 1}):
                raise ValueError(f"Signal column '{column}' must contain only boolean-like values.")

        for column in ("stop_distance", "take_profit_distance"):
            numeric = pd.to_numeric(signals[column], errors="coerce")
            if ((numeric < 0) & numeric.notna()).any():
                raise ValueError(f"Signal column '{column}' must be non-negative when provided.")

    @staticmethod
    def _to_float(value: Any) -> float | None:
        if value is None or pd.isna(value):
            return None
        result = float(value)
        if isnan(result):
            return None
        return result

    @staticmethod
    def _size_position(balance: float, entry_price: float, execution: ExecutionConfig) -> float:
        quantity = (balance * execution.size_fraction) / entry_price
        if quantity <= 0:
            raise ValueError("Calculated position size must be positive.")
        return quantity

    @staticmethod
    def _signed_price_delta(side: str) -> int:
        return 1 if side == "long" else -1

    def _apply_fill_adjustment(
        self,
        raw_price: float,
        side: str,
        is_entry: bool,
        execution: ExecutionConfig,
    ) -> float:
        half_spread = execution.spread / 2.0
        slip = execution.slippage
        if side == "long":
            return raw_price + half_spread + slip if is_entry else raw_price - half_spread - slip
        return raw_price - half_spread - slip if is_entry else raw_price + half_spread + slip

    def _risk_prices(
        self,
        side: str,
        entry_price: float,
        stop_distance: float | None,
        take_profit_distance: float | None,
    ) -> tuple[float | None, float | None]:
        stop_price = None
        take_profit_price = None
        if stop_distance is not None:
            stop_price = entry_price - stop_distance if side == "long" else entry_price + stop_distance
        if take_profit_distance is not None:
            take_profit_price = entry_price + take_profit_distance if side == "long" else entry_price - take_profit_distance
        return stop_price, take_profit_price

    def _resolve_protective_exit(self, position: Position, bar: pd.Series) -> tuple[str | None, float | None]:
        open_price = float(bar["open"])
        high = float(bar["high"])
        low = float(bar["low"])
        if position.side == "long":
            if position.stop_price is not None and open_price <= position.stop_price:
                return "stop_loss_gap", open_price
            if position.take_profit_price is not None and open_price >= position.take_profit_price:
                return "take_profit_gap", float(position.take_profit_price)
            stop_hit = position.stop_price is not None and low <= position.stop_price
            target_hit = position.take_profit_price is not None and high >= position.take_profit_price
            if stop_hit and target_hit:
                return "stop_loss", float(position.stop_price)
            if stop_hit:
                return "stop_loss", float(position.stop_price)
            if target_hit:
                return "take_profit", float(position.take_profit_price)
            return None, None

        if position.stop_price is not None and open_price >= position.stop_price:
            return "stop_loss_gap", open_price
        if position.take_profit_price is not None and open_price <= position.take_profit_price:
            return "take_profit_gap", float(position.take_profit_price)
        stop_hit = position.stop_price is not None and high >= position.stop_price
        target_hit = position.take_profit_price is not None and low <= position.take_profit_price
        if stop_hit and target_hit:
            return "stop_loss", float(position.stop_price)
        if stop_hit:
            return "stop_loss", float(position.stop_price)
        if target_hit:
            return "take_profit", float(position.take_profit_price)
        return None, None

    def _mark_to_market(
        self,
        balance: float,
        position: Position | None,
        close_price: float,
        execution: ExecutionConfig,
    ) -> tuple[float, float]:
        if position is None:
            return balance, 0.0
        mark_price = self._apply_fill_adjustment(
            raw_price=close_price,
            side=position.side,
            is_entry=False,
            execution=execution,
        )
        unrealized = self._signed_price_delta(position.side) * position.quantity * (mark_price - position.entry_price)
        estimated_exit_commission = position.quantity * execution.commission_per_unit
        return balance + unrealized - estimated_exit_commission, unrealized - estimated_exit_commission

    def _close_position(
        self,
        position: Position,
        exit_index: int,
        exit_time: pd.Timestamp,
        raw_exit_price: float,
        reason: str,
        balance: float,
        execution: ExecutionConfig,
    ) -> tuple[None, Trade, float]:
        starting_balance = balance + position.entry_commission
        exit_fill = self._apply_fill_adjustment(
            raw_price=raw_exit_price,
            side=position.side,
            is_entry=False,
            execution=execution,
        )
        exit_commission = position.quantity * execution.commission_per_unit
        gross_pnl = self._signed_price_delta(position.side) * position.quantity * (exit_fill - position.entry_price)
        net_pnl = gross_pnl - position.entry_commission - exit_commission
        balance += gross_pnl - exit_commission
        trade = Trade(
            side=position.side,
            entry_index=position.entry_index,
            exit_index=exit_index,
            entry_time=position.entry_time,
            exit_time=exit_time.isoformat(),
            entry_price=position.entry_price,
            exit_price=exit_fill,
            quantity=position.quantity,
            gross_pnl=gross_pnl,
            net_pnl=net_pnl,
            return_pct=net_pnl / max(starting_balance, 1.0),
            bars_held=int(exit_index - position.entry_index),
            exit_reason=reason,
            entry_commission=position.entry_commission,
            exit_commission=exit_commission,
        )
        return None, trade, balance
