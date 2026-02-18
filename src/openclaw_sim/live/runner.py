from __future__ import annotations

import datetime as dt
import os
import time
from dataclasses import dataclass

from openclaw_sim.config import SimConfig
from openclaw_sim.engine.market import MarketSimulator
from openclaw_sim.live.feeds import PolymarketFeedClient, with_retry
from openclaw_sim.live.reporter import LiveReporter, build_metrics
from openclaw_sim.live.state import RuntimeState, load_state, save_state
from openclaw_sim.models import Portfolio
from openclaw_sim.strategy.agent import OpenClawLikeAgent


@dataclass(frozen=True)
class LivePaperConfig:
    market_a_token: str
    market_b_token: str
    interval_sec: int = 300
    state_path: str = "data/live_state.json"
    log_path: str = "reports/live_paper.log"
    max_runtime_min: int = 0


class LivePaperRunner:
    def __init__(
        self,
        sim_cfg: SimConfig,
        live_cfg: LivePaperConfig,
        feed_client: PolymarketFeedClient | None = None,
    ) -> None:
        self.sim_cfg = sim_cfg
        self.live_cfg = live_cfg
        self.feed = feed_client or PolymarketFeedClient()
        os.makedirs(os.path.dirname(live_cfg.log_path) or ".", exist_ok=True)
        os.makedirs(os.path.dirname(live_cfg.state_path) or ".", exist_ok=True)
        self.market = MarketSimulator(cfg=sim_cfg, seed=42)
        self.agent = OpenClawLikeAgent(cfg=sim_cfg)
        self.reporter = LiveReporter(log_path=live_cfg.log_path)
        self.state = self._init_state()
        self.day_anchor = self._calc_day_anchor(self.state.last_ts or int(time.time()))
        self.day_start_equity = self.state.portfolio.equity_curve[-1] if self.state.portfolio.equity_curve else sim_cfg.initial_cash

    def _init_state(self) -> RuntimeState:
        loaded = load_state(self.live_cfg.state_path)
        if loaded is not None:
            return loaded
        now = int(time.time())
        portfolio = Portfolio(cash=self.sim_cfg.initial_cash, equity_curve=[self.sim_cfg.initial_cash])
        return RuntimeState(
            started_ts=now,
            last_ts=now,
            portfolio=portfolio,
            last_prices={},
            heartbeat_ok=True,
            error_count=0,
        )

    def _calc_day_anchor(self, ts: int) -> int:
        d = dt.datetime.fromtimestamp(ts, tz=dt.UTC).date()
        return int(dt.datetime(d.year, d.month, d.day, tzinfo=dt.UTC).timestamp())

    def _maybe_roll_day(self, ts: int) -> None:
        anchor = self._calc_day_anchor(ts)
        if anchor != self.day_anchor:
            self.day_anchor = anchor
            self.day_start_equity = self.state.portfolio.equity_curve[-1] if self.state.portfolio.equity_curve else self.sim_cfg.initial_cash

    def _fetch_prices(self) -> tuple[float, float]:
        a = with_retry(lambda: self.feed.fetch_mid_price(self.live_cfg.market_a_token), retries=3)
        b = with_retry(lambda: self.feed.fetch_mid_price(self.live_cfg.market_b_token), retries=3)
        return float(a), float(b)

    def run_once(self, ts: int | None = None) -> None:
        ts = int(ts or time.time())
        self._maybe_roll_day(ts)

        try:
            pa, pb = self._fetch_prices()
            self.market.markets["election_yes"].price = pa
            self.market.markets["policy_yes"].price = pb
            self.market.markets["election_yes"].true_probability = pa
            self.market.markets["policy_yes"].true_probability = pb
            self.state.last_prices = {"election_yes": pa, "policy_yes": pb}

            # Current live signal defaults; will be replaced by external stream integration.
            news = 0.0
            polls = 0.0
            social = 0.0

            decisions = self.agent.generate_decisions(
                ts=ts,
                portfolio=self.state.portfolio,
                market_prices={"election_yes": pa, "policy_yes": pb},
                market_truth={"election_yes": pa, "policy_yes": pb},
                news=news,
                polls=polls,
                social=social,
            )
            for d in decisions:
                self.market.execute_order(self.state.portfolio, ts=ts, market=d.market, side=d.side, notional=d.notional)

            equity = self.market.mark_to_market(self.state.portfolio)
            self.state.portfolio.equity_curve.append(equity)
            self.state.last_ts = ts
            self.state.heartbeat_ok = True
        except Exception:  # noqa: BLE001
            self.state.error_count += 1
            self.state.heartbeat_ok = False
            self.state.last_ts = ts

        metrics = build_metrics(
            ts=ts,
            state=self.state,
            initial_cash=self.sim_cfg.initial_cash,
            day_start_equity=self.day_start_equity,
        )
        self.reporter.emit(metrics)
        save_state(self.live_cfg.state_path, self.state)

    def run_forever(self) -> None:
        started = int(time.time())
        while True:
            self.run_once()
            if self.live_cfg.max_runtime_min > 0:
                elapsed_min = (int(time.time()) - started) / 60.0
                if elapsed_min >= self.live_cfg.max_runtime_min:
                    break
            time.sleep(self.live_cfg.interval_sec)
