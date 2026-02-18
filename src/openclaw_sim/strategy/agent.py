from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field

from openclaw_sim.config import SimConfig
from openclaw_sim.models import Portfolio


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


@dataclass
class AgentDecision:
    market: str
    side: str
    notional: float


@dataclass
class OpenClawLikeAgent:
    cfg: SimConfig
    cooldown: dict[str, int] = field(default_factory=dict)
    spread_hist: deque[float] = field(default_factory=lambda: deque(maxlen=48))
    last_trade_ts: int = -1
    entry_ts: dict[str, int] = field(default_factory=dict)
    prev_signal_strength: float = 0.0
    shock_cooldown: int = 0

    def estimate_fair(self, news: float, polls: float, social: float, base: float) -> float:
        signal = 0.5 * news + 0.35 * polls + 0.15 * social
        return clamp(base + 0.8 * signal, 0.02, 0.98)

    def _spread_zscore(self, spread: float) -> float:
        self.spread_hist.append(spread)
        if len(self.spread_hist) < 12:
            return 0.0
        xs = list(self.spread_hist)
        mean = sum(xs) / len(xs)
        var = sum((x - mean) ** 2 for x in xs) / len(xs)
        std = math.sqrt(var)
        if std == 0.0:
            return 0.0
        return (spread - mean) / std

    def generate_decisions(
        self,
        ts: int,
        portfolio: Portfolio,
        market_prices: dict[str, float],
        market_truth: dict[str, float],
        news: float,
        polls: float,
        social: float,
    ) -> list[AgentDecision]:
        decisions: list[AgentDecision] = []
        spread = market_prices["election_yes"] - market_prices["policy_yes"]
        spread_z = self._spread_zscore(spread)
        signal_strength = abs(news) + abs(polls) + abs(social)
        signal_jump = abs(signal_strength - self.prev_signal_strength)
        self.prev_signal_strength = signal_strength

        # Low-frequency gate to reduce churn on weak-signal regimes.
        min_interval = 2 * 3600
        can_trade_now = self.last_trade_ts < 0 or (ts - self.last_trade_ts) >= min_interval
        if signal_jump > 0.8:
            self.shock_cooldown = 2
        if self.shock_cooldown > 0:
            self.shock_cooldown -= 1

        election_fair = self.estimate_fair(news, polls, social, base=0.5)
        policy_fair = clamp(0.55 * election_fair + 0.45 * self.estimate_fair(news, polls, social, base=0.44), 0.02, 0.98)

        fair_map = {"election_yes": election_fair, "policy_yes": policy_fair}
        net_edge = abs(election_fair - market_prices["election_yes"]) + abs(policy_fair - market_prices["policy_yes"])
        weak_regime = signal_strength < 0.35 and abs(spread_z) < 1.2

        if not can_trade_now or weak_regime or self.shock_cooldown > 0:
            # Time-stop exits still allowed during no-entry windows.
            max_hold = 24 * 3600
            for market in ("election_yes", "policy_yes"):
                pos = portfolio.positions.get(market)
                if not pos or pos.quantity <= 0:
                    self.entry_ts.pop(market, None)
                    continue
                opened = self.entry_ts.get(market)
                if opened is not None and (ts - opened) >= max_hold:
                    decisions.append(
                        AgentDecision(
                            market=market,
                            side="sell",
                            notional=min(pos.quantity * market_prices[market], self.cfg.max_trade_notional * 0.5),
                        )
                    )
            return decisions

        for market, fair in fair_map.items():
            cd = self.cooldown.get(market, 0)
            if cd > 0:
                self.cooldown[market] = cd - 1
                continue

            price = market_prices[market]
            edge = fair - price

            pos = portfolio.positions.get(market)
            # Use contract payout notion (qty * 1.0) as exposure proxy.
            current_notional = pos.quantity if pos else 0.0
            available = max(0.0, self.cfg.max_position_notional - current_notional)

            # Only trade directional legs with sufficient signal and edge.
            if edge > 0.03 and signal_strength > 0.45 and net_edge > 0.06 and available > 0:
                size_factor = min(1.0, edge / 0.08)
                notional = min(self.cfg.max_trade_notional * 0.65 * size_factor, available)
                decisions.append(AgentDecision(market=market, side="buy", notional=notional))
            elif edge < -0.03 and signal_strength > 0.45 and pos and pos.quantity > 0:
                size_factor = min(1.0, abs(edge) / 0.08)
                notional = min(self.cfg.max_trade_notional * 0.65 * size_factor, pos.quantity * price)
                decisions.append(AgentDecision(market=market, side="sell", notional=notional))

            if pos and pos.quantity > 0 and price < pos.avg_price * (1 - self.cfg.stop_loss_pct):
                decisions.append(AgentDecision(market=market, side="sell", notional=min(pos.quantity * price, self.cfg.max_trade_notional)))
                self.cooldown[market] = self.cfg.cooldown_steps

            if pos and pos.quantity > 0:
                self.entry_ts.setdefault(market, ts)
            else:
                self.entry_ts.pop(market, None)

            # Time-stop: force partial exit when holding too long.
            max_hold = 24 * 3600
            opened = self.entry_ts.get(market)
            if opened is not None and (ts - opened) >= max_hold and pos and pos.quantity > 0:
                decisions.append(
                    AgentDecision(
                        market=market,
                        side="sell",
                        notional=min(pos.quantity * price, self.cfg.max_trade_notional * 0.5),
                    )
                )

        # Pair-trade spread z-score entry/exit (mean reversion).
        if spread_z > 1.8:
            decisions.append(AgentDecision("election_yes", "sell", self.cfg.max_trade_notional * 0.45))
            decisions.append(AgentDecision("policy_yes", "buy", self.cfg.max_trade_notional * 0.45))
        elif spread_z < -1.8:
            decisions.append(AgentDecision("election_yes", "buy", self.cfg.max_trade_notional * 0.45))
            decisions.append(AgentDecision("policy_yes", "sell", self.cfg.max_trade_notional * 0.45))
        elif abs(spread_z) < 0.4:
            # Flatten gradually near spread mean.
            for market in ("election_yes", "policy_yes"):
                pos = portfolio.positions.get(market)
                if pos and pos.quantity > 0:
                    decisions.append(AgentDecision(market, "sell", min(pos.quantity * market_prices[market], self.cfg.max_trade_notional * 0.35)))

        if decisions:
            self.last_trade_ts = ts
        return decisions
