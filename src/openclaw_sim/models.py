from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict


@dataclass
class MarketState:
    name: str
    price: float
    true_probability: float
    liquidity: float = 2_000_000.0


@dataclass
class Position:
    market: str
    quantity: float = 0.0
    avg_price: float = 0.0


@dataclass
class Portfolio:
    cash: float
    positions: Dict[str, Position] = field(default_factory=dict)
    equity_curve: list[float] = field(default_factory=list)
    trade_count: int = 0


@dataclass
class Trade:
    ts: int
    market: str
    side: str
    quantity: float
    price: float
    fee: float


@dataclass
class SignalSnapshot:
    ts: int
    news_signal: float
    poll_signal: float
    social_signal: float
