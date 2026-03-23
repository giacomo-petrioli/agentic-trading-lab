from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Literal


Side = Literal["long", "short"]


@dataclass
class PendingEntry:
    side: Side
    signal_index: int
    stop_distance: float | None
    take_profit_distance: float | None


@dataclass
class PendingExit:
    signal_index: int
    reason: str


@dataclass
class Position:
    side: Side
    entry_index: int
    entry_time: str
    entry_price: float
    quantity: float
    stop_price: float | None
    take_profit_price: float | None
    entry_commission: float


@dataclass
class Trade:
    side: Side
    entry_index: int
    exit_index: int
    entry_time: str
    exit_time: str
    entry_price: float
    exit_price: float
    quantity: float
    gross_pnl: float
    net_pnl: float
    return_pct: float
    bars_held: int
    exit_reason: str
    entry_commission: float
    exit_commission: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
