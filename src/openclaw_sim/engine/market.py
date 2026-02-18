from __future__ import annotations

import random
from dataclasses import dataclass

from openclaw_sim.config import SimConfig
from openclaw_sim.models import MarketState, Portfolio, Position, Trade


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


class MarketSimulator:
    def __init__(self, cfg: SimConfig, seed: int) -> None:
        self.cfg = cfg
        self.rng = random.Random(seed)
        self.markets: dict[str, MarketState] = {
            "election_yes": MarketState("election_yes", price=0.50, true_probability=0.50),
            "policy_yes": MarketState("policy_yes", price=0.44, true_probability=0.44),
        }

    def update(self, combined_signal: float) -> None:
        """Update latent truth then let market lag behind, creating inefficiency."""
        e = self.markets["election_yes"]
        p = self.markets["policy_yes"]

        e.true_probability = clamp(
            e.true_probability + 0.25 * combined_signal + self.rng.gauss(0.0, 0.003), 0.02, 0.98
        )
        p.true_probability = clamp(
            p.true_probability + 0.18 * combined_signal + 0.12 * (e.true_probability - 0.5), 0.02, 0.98
        )

        for m in self.markets.values():
            lagged = m.price + self.cfg.pricing_lag * (m.true_probability - m.price)
            noisy = lagged + self.rng.gauss(0.0, self.cfg.noise_strength)
            m.price = clamp(noisy, 0.01, 0.99)

    def execute_order(self, portfolio: Portfolio, ts: int, market: str, side: str, notional: float) -> Trade | None:
        if notional <= 0:
            return None

        m = self.markets[market]
        mid = m.price
        spread = 0.0008 + 0.002 * (notional / max(m.liquidity, 1.0))
        slippage = spread + self.cfg.latency_penalty_bps / 10_000.0

        fill_price = clamp(mid + slippage if side == "buy" else mid - slippage, 0.01, 0.99)
        qty = notional / fill_price
        fee = notional * self.cfg.fee_rate

        pos = portfolio.positions.setdefault(market, Position(market))

        if side == "buy":
            total_cost = qty * fill_price + fee
            if total_cost > portfolio.cash:
                return None
            new_qty = pos.quantity + qty
            if new_qty <= 0:
                return None
            pos.avg_price = ((pos.avg_price * pos.quantity) + (fill_price * qty)) / new_qty
            pos.quantity = new_qty
            portfolio.cash -= total_cost
        else:
            sell_qty = min(qty, pos.quantity)
            if sell_qty <= 0:
                return None
            proceeds = sell_qty * fill_price - fee
            portfolio.cash += proceeds
            pos.quantity -= sell_qty
            if pos.quantity == 0:
                pos.avg_price = 0.0
            qty = sell_qty

        portfolio.trade_count += 1
        return Trade(ts=ts, market=market, side=side, quantity=qty, price=fill_price, fee=fee)

    def mark_to_market(self, portfolio: Portfolio) -> float:
        equity = portfolio.cash
        for market, pos in portfolio.positions.items():
            if pos.quantity <= 0:
                continue
            equity += pos.quantity * self.markets[market].price
        return equity
