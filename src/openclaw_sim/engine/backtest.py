from __future__ import annotations

import math
from dataclasses import dataclass

from openclaw_sim.config import SimConfig
from openclaw_sim.data.csv_feed import load_price_ticks
from openclaw_sim.data.synthetic import SyntheticEventFeed
from openclaw_sim.engine.market import MarketSimulator
from openclaw_sim.models import Portfolio
from openclaw_sim.strategy.agent import OpenClawLikeAgent


@dataclass
class BacktestReport:
    initial_equity: float
    final_equity: float
    total_return_pct: float
    max_drawdown_pct: float
    sharpe_like: float
    trade_count: int


def explain_report_for_beginner(report: BacktestReport) -> list[str]:
    return [
        f"总收益率 {report.total_return_pct:.2f}%：从初始资金到结束资金的增长比例。",
        f"最大回撤 {report.max_drawdown_pct:.2f}%：中途从高点回落的最坏幅度，越低越稳。",
        f"交易笔数 {report.trade_count}：策略交易活跃度，高频策略通常更高。",
        f"Sharpe-like {report.sharpe_like:.2f}：单位波动获得的收益，越高通常越好。",
    ]


def _max_drawdown(equity_curve: list[float]) -> float:
    peak = equity_curve[0]
    max_dd = 0.0
    for x in equity_curve:
        peak = max(peak, x)
        dd = (peak - x) / peak if peak > 0 else 0.0
        max_dd = max(max_dd, dd)
    return max_dd


def _sharpe_like(equity_curve: list[float], annual_factor: float = 365.0) -> float:
    if len(equity_curve) < 3:
        return 0.0
    rets = []
    for i in range(1, len(equity_curve)):
        prev = equity_curve[i - 1]
        curr = equity_curve[i]
        if prev <= 0:
            continue
        rets.append((curr - prev) / prev)
    if not rets:
        return 0.0
    mean = sum(rets) / len(rets)
    var = sum((r - mean) ** 2 for r in rets) / max(1, len(rets) - 1)
    std = math.sqrt(var)
    if std == 0:
        return 0.0
    return (mean / std) * math.sqrt(annual_factor)


def run_backtest(days: int = 7, seed: int = 42, cfg: SimConfig | None = None) -> BacktestReport:
    cfg = cfg or SimConfig()
    steps = days * cfg.steps_per_day

    feed = SyntheticEventFeed(seed=seed)
    market = MarketSimulator(cfg=cfg, seed=seed + 1)
    agent = OpenClawLikeAgent(cfg=cfg)
    portfolio = Portfolio(cash=cfg.initial_cash)

    portfolio.equity_curve.append(cfg.initial_cash)

    for ts in range(steps):
        sig = feed.sample(ts)
        combined = 0.45 * sig.news_signal + 0.35 * sig.poll_signal + 0.20 * sig.social_signal
        market.update(combined_signal=combined)

        prices = {k: v.price for k, v in market.markets.items()}
        truth = {k: v.true_probability for k, v in market.markets.items()}

        decisions = agent.generate_decisions(
            ts=ts,
            portfolio=portfolio,
            market_prices=prices,
            market_truth=truth,
            news=sig.news_signal,
            polls=sig.poll_signal,
            social=sig.social_signal,
        )

        for d in decisions:
            market.execute_order(portfolio, ts=ts, market=d.market, side=d.side, notional=d.notional)

        portfolio.equity_curve.append(market.mark_to_market(portfolio))

    initial = portfolio.equity_curve[0]
    final = portfolio.equity_curve[-1]
    total_ret = (final - initial) / initial * 100.0

    return BacktestReport(
        initial_equity=initial,
        final_equity=final,
        total_return_pct=total_ret,
        max_drawdown_pct=_max_drawdown(portfolio.equity_curve) * 100.0,
        sharpe_like=_sharpe_like(portfolio.equity_curve),
        trade_count=portfolio.trade_count,
    )


def run_backtest_from_csv(csv_path: str, seed: int = 42, cfg: SimConfig | None = None) -> BacktestReport:
    cfg = cfg or SimConfig()
    ticks = load_price_ticks(csv_path)

    market = MarketSimulator(cfg=cfg, seed=seed + 1)
    agent = OpenClawLikeAgent(cfg=cfg)
    portfolio = Portfolio(cash=cfg.initial_cash)
    portfolio.equity_curve.append(cfg.initial_cash)

    for tick in ticks:
        market.markets["election_yes"].price = tick.election_price
        market.markets["policy_yes"].price = tick.policy_price

        market.markets["election_yes"].true_probability = tick.election_price
        market.markets["policy_yes"].true_probability = tick.policy_price

        prices = {k: v.price for k, v in market.markets.items()}
        truth = {k: v.true_probability for k, v in market.markets.items()}

        decisions = agent.generate_decisions(
            ts=tick.ts,
            portfolio=portfolio,
            market_prices=prices,
            market_truth=truth,
            news=tick.news_signal,
            polls=tick.poll_signal,
            social=tick.social_signal,
        )

        for d in decisions:
            market.execute_order(portfolio, ts=tick.ts, market=d.market, side=d.side, notional=d.notional)

        portfolio.equity_curve.append(market.mark_to_market(portfolio))

    initial = portfolio.equity_curve[0]
    final = portfolio.equity_curve[-1]
    total_ret = (final - initial) / initial * 100.0

    return BacktestReport(
        initial_equity=initial,
        final_equity=final,
        total_return_pct=total_ret,
        max_drawdown_pct=_max_drawdown(portfolio.equity_curve) * 100.0,
        sharpe_like=_sharpe_like(portfolio.equity_curve),
        trade_count=portfolio.trade_count,
    )
