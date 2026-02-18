from __future__ import annotations

import json
import os
from dataclasses import dataclass

from openclaw_sim.models import Portfolio, Position


@dataclass
class RuntimeState:
    started_ts: int
    last_ts: int
    portfolio: Portfolio
    last_prices: dict[str, float]
    heartbeat_ok: bool = True
    error_count: int = 0


def _serialize_positions(portfolio: Portfolio) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {}
    for market, pos in portfolio.positions.items():
        out[market] = {"quantity": pos.quantity, "avg_price": pos.avg_price}
    return out


def _deserialize_positions(raw: dict[str, dict[str, float]]) -> dict[str, Position]:
    out: dict[str, Position] = {}
    for market, p in raw.items():
        out[market] = Position(market=market, quantity=float(p["quantity"]), avg_price=float(p["avg_price"]))
    return out


def save_state(path: str, state: RuntimeState) -> None:
    payload = {
        "started_ts": state.started_ts,
        "last_ts": state.last_ts,
        "cash": state.portfolio.cash,
        "positions": _serialize_positions(state.portfolio),
        "equity_curve": state.portfolio.equity_curve[-5000:],
        "trade_count": state.portfolio.trade_count,
        "last_prices": state.last_prices,
        "heartbeat_ok": state.heartbeat_ok,
        "error_count": state.error_count,
    }
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=True)
    os.replace(tmp, path)


def load_state(path: str) -> RuntimeState | None:
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        payload = json.load(f)
    portfolio = Portfolio(
        cash=float(payload["cash"]),
        positions=_deserialize_positions(payload.get("positions", {})),
        equity_curve=[float(x) for x in payload.get("equity_curve", [])],
        trade_count=int(payload.get("trade_count", 0)),
    )
    return RuntimeState(
        started_ts=int(payload.get("started_ts", 0)),
        last_ts=int(payload.get("last_ts", 0)),
        portfolio=portfolio,
        last_prices={k: float(v) for k, v in payload.get("last_prices", {}).items()},
        heartbeat_ok=bool(payload.get("heartbeat_ok", True)),
        error_count=int(payload.get("error_count", 0)),
    )

