from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass

from openclaw_sim.live.state import RuntimeState


@dataclass(frozen=True)
class LiveMetrics:
    ts: int
    equity: float
    pnl_abs: float
    pnl_pct: float
    day_pnl_pct: float
    max_drawdown_pct: float
    trade_count_total: int
    open_positions: dict[str, float]
    last_prices: dict[str, float]
    heartbeat_ok: bool


def _max_drawdown_pct(equity_curve: list[float]) -> float:
    if not equity_curve:
        return 0.0
    peak = equity_curve[0]
    worst = 0.0
    for eq in equity_curve:
        peak = max(peak, eq)
        dd = (peak - eq) / peak if peak > 0 else 0.0
        worst = max(worst, dd)
    return worst * 100.0


def build_metrics(ts: int, state: RuntimeState, initial_cash: float, day_start_equity: float) -> LiveMetrics:
    equity = state.portfolio.equity_curve[-1] if state.portfolio.equity_curve else state.portfolio.cash
    pnl_abs = equity - initial_cash
    pnl_pct = (pnl_abs / initial_cash) * 100.0 if initial_cash > 0 else 0.0
    day_pnl_pct = ((equity - day_start_equity) / day_start_equity) * 100.0 if day_start_equity > 0 else 0.0
    open_positions = {m: p.quantity for m, p in state.portfolio.positions.items() if p.quantity > 0}
    return LiveMetrics(
        ts=ts,
        equity=equity,
        pnl_abs=pnl_abs,
        pnl_pct=pnl_pct,
        day_pnl_pct=day_pnl_pct,
        max_drawdown_pct=_max_drawdown_pct(state.portfolio.equity_curve),
        trade_count_total=state.portfolio.trade_count,
        open_positions=open_positions,
        last_prices=state.last_prices,
        heartbeat_ok=state.heartbeat_ok,
    )


class LiveReporter:
    def __init__(self, log_path: str) -> None:
        self.log_path = log_path

    def emit(self, metrics: LiveMetrics) -> None:
        ts_iso = dt.datetime.fromtimestamp(metrics.ts, tz=dt.UTC).isoformat()
        human = (
            f"[{ts_iso}] equity=${metrics.equity:,.2f} pnl={metrics.pnl_pct:.2f}% "
            f"day={metrics.day_pnl_pct:.2f}% mdd={metrics.max_drawdown_pct:.2f}% "
            f"trades={metrics.trade_count_total} hb={int(metrics.heartbeat_ok)}"
        )
        print(human)

        payload = {
            "ts": metrics.ts,
            "ts_iso": ts_iso,
            "equity": metrics.equity,
            "pnl_abs": metrics.pnl_abs,
            "pnl_pct": metrics.pnl_pct,
            "day_pnl_pct": metrics.day_pnl_pct,
            "max_drawdown_pct": metrics.max_drawdown_pct,
            "trade_count_total": metrics.trade_count_total,
            "open_positions": metrics.open_positions,
            "last_prices": metrics.last_prices,
            "heartbeat_ok": metrics.heartbeat_ok,
        }
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(payload, ensure_ascii=True) + "\n")

