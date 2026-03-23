from __future__ import annotations

from math import sqrt
from typing import Any

import pandas as pd

from atl.backtest.engine import BacktestResult
from atl.config.models import SplitConfig
from atl.utils.timeframes import timeframe_to_minutes


def evaluate_backtest(result: BacktestResult, timeframe: str, split: SplitConfig | None = None) -> dict[str, Any]:
    split = split or SplitConfig(enabled=False)
    metrics = _compute_metrics(
        trades=result.trades,
        equity_curve=result.equity_curve,
        initial_capital=result.initial_capital,
        timeframe=timeframe,
    )
    if split.enabled:
        metrics["splits"] = _compute_split_metrics(result, timeframe, split)
    return metrics


def _compute_metrics(
    trades: pd.DataFrame,
    equity_curve: pd.DataFrame,
    initial_capital: float,
    timeframe: str,
) -> dict[str, Any]:
    equity = equity_curve["equity"] if not equity_curve.empty else pd.Series([initial_capital], dtype=float)
    net_profit = float(equity.iloc[-1] - initial_capital) if not equity.empty else 0.0
    net_return = float(net_profit / initial_capital) if initial_capital > 0 else 0.0
    max_drawdown = _max_drawdown(equity)
    sharpe = _sharpe_ratio(equity_curve["equity"], timeframe) if not equity_curve.empty else 0.0
    sortino = _sortino_ratio(equity_curve["equity"], timeframe) if not equity_curve.empty else 0.0

    if trades.empty:
        return {
            "net_return": net_return,
            "net_profit": net_profit,
            "profit_factor": None,
            "win_rate": 0.0,
            "max_drawdown": max_drawdown,
            "return_to_drawdown": None,
            "sharpe": sharpe,
            "sortino": sortino,
            "trade_count": 0,
            "long_trade_count": 0,
            "short_trade_count": 0,
            "avg_trade": 0.0,
            "expectancy": 0.0,
            "expectancy_pct": 0.0,
            "avg_win": 0.0,
            "avg_loss": 0.0,
            "payoff_ratio": None,
            "best_trade": 0.0,
            "worst_trade": 0.0,
            "median_trade": 0.0,
            "trade_pnl_std": 0.0,
            "avg_bars_held": 0.0,
            "exposure": _exposure(equity_curve),
            "gross_profit": 0.0,
            "gross_loss": 0.0,
            "long_net_profit": 0.0,
            "short_net_profit": 0.0,
            "trade_concentration_top_1_share": None,
            "trade_concentration_top_3_share": None,
        }

    winners = trades[trades["net_pnl"] > 0]
    losers = trades[trades["net_pnl"] < 0]
    gross_profit = float(winners["net_pnl"].sum())
    gross_loss = float(losers["net_pnl"].sum())
    long_trades = trades[trades["side"] == "long"]
    short_trades = trades[trades["side"] == "short"]
    avg_trade = float(trades["net_pnl"].mean())
    avg_win = float(winners["net_pnl"].mean()) if not winners.empty else 0.0
    avg_loss = float(losers["net_pnl"].mean()) if not losers.empty else 0.0
    profit_factor = float(gross_profit / abs(gross_loss)) if gross_loss < 0 else None
    payoff_ratio = float(avg_win / abs(avg_loss)) if avg_loss < 0 else None

    return {
        "net_return": net_return,
        "net_profit": net_profit,
        "profit_factor": profit_factor,
        "win_rate": float((trades["net_pnl"] > 0).mean()),
        "max_drawdown": max_drawdown,
        "return_to_drawdown": _return_to_drawdown(net_return, max_drawdown),
        "sharpe": sharpe,
        "sortino": sortino,
        "trade_count": int(len(trades)),
        "long_trade_count": int(len(long_trades)),
        "short_trade_count": int(len(short_trades)),
        "avg_trade": avg_trade,
        "expectancy": avg_trade,
        "expectancy_pct": float(avg_trade / initial_capital) if initial_capital > 0 else 0.0,
        "avg_win": avg_win,
        "avg_loss": avg_loss,
        "payoff_ratio": payoff_ratio,
        "best_trade": float(trades["net_pnl"].max()),
        "worst_trade": float(trades["net_pnl"].min()),
        "median_trade": float(trades["net_pnl"].median()),
        "trade_pnl_std": float(trades["net_pnl"].std(ddof=0)),
        "avg_bars_held": float(trades["bars_held"].mean()) if "bars_held" in trades.columns else 0.0,
        "exposure": _exposure(equity_curve),
        "gross_profit": gross_profit,
        "gross_loss": gross_loss,
        "long_net_profit": float(long_trades["net_pnl"].sum()),
        "short_net_profit": float(short_trades["net_pnl"].sum()),
        "trade_concentration_top_1_share": _trade_concentration_share(trades["net_pnl"], top_n=1),
        "trade_concentration_top_3_share": _trade_concentration_share(trades["net_pnl"], top_n=3),
    }


def _compute_split_metrics(result: BacktestResult, timeframe: str, split: SplitConfig) -> dict[str, Any]:
    normalized = split.normalized()
    equity_curve = result.equity_curve.reset_index(drop=True)
    trades = result.trades.reset_index(drop=True)
    n = len(equity_curve)
    train_end = int(n * normalized.train_ratio)
    validation_end = train_end + int(n * normalized.validation_ratio)
    partitions = {
        "in_sample": (0, train_end),
        "validation": (train_end, validation_end),
        "test": (validation_end, n),
    }
    outputs: dict[str, Any] = {}
    for name, (start_idx, end_idx) in partitions.items():
        equity_segment = equity_curve.iloc[start_idx:end_idx].copy()
        if equity_segment.empty:
            outputs[name] = {"trade_count": 0}
            continue
        trade_segment = trades[(trades["exit_index"] >= start_idx) & (trades["exit_index"] < end_idx)].copy()
        outputs[name] = _compute_metrics(
            trades=trade_segment,
            equity_curve=equity_segment,
            initial_capital=float(equity_segment["equity"].iloc[0]),
            timeframe=timeframe,
        )
    return outputs


def _max_drawdown(equity: pd.Series) -> float:
    if equity.empty:
        return 0.0
    running_max = equity.cummax()
    drawdown = (equity / running_max) - 1.0
    return float(drawdown.min())


def _periods_per_year(timeframe: str) -> float:
    minutes = timeframe_to_minutes(timeframe)
    return (365.0 * 24.0 * 60.0) / minutes


def _sharpe_ratio(equity: pd.Series, timeframe: str) -> float:
    returns = equity.pct_change().dropna()
    std = returns.std(ddof=0)
    if returns.empty or pd.isna(std) or std == 0:
        return 0.0
    return float((returns.mean() / std) * sqrt(_periods_per_year(timeframe)))


def _sortino_ratio(equity: pd.Series, timeframe: str) -> float:
    returns = equity.pct_change().dropna()
    downside = returns[returns < 0]
    downside_std = downside.std(ddof=0)
    if returns.empty or pd.isna(downside_std) or downside_std == 0:
        return 0.0
    return float((returns.mean() / downside_std) * sqrt(_periods_per_year(timeframe)))


def _exposure(equity_curve: pd.DataFrame) -> float:
    if equity_curve.empty:
        return 0.0
    return float(equity_curve["position_side"].notna().mean())


def _return_to_drawdown(net_return: float, max_drawdown: float) -> float | None:
    if max_drawdown >= 0:
        return None
    return float(net_return / abs(max_drawdown))


def _trade_concentration_share(series: pd.Series, top_n: int) -> float | None:
    winners = series[series > 0].sort_values(ascending=False)
    if winners.empty:
        return None
    return float(winners.head(top_n).sum() / winners.sum())
