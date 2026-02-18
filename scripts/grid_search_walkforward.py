from __future__ import annotations

import argparse
import csv
from dataclasses import replace

from openclaw_sim.config import SimConfig
from openclaw_sim.engine.backtest import run_backtest_from_csv


def count_rows(csv_path: str) -> int:
    with open(csv_path, "r", encoding="utf-8") as f:
        return sum(1 for _ in f) - 1


def tail_csv(src: str, dst: str, rows: int) -> None:
    with open(src, "r", encoding="utf-8") as f:
        reader = list(csv.reader(f))
    head = reader[0]
    body = reader[1:]
    sub = body[-rows:] if rows < len(body) else body
    with open(dst, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(head)
        w.writerows(sub)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--csv", default="data/backtest_input_bestpair_30d.csv")
    p.add_argument("--out-grid", default="reports/grid_search_results.csv")
    p.add_argument("--out-wf", default="reports/walkforward_results.csv")
    args = p.parse_args()

    base = SimConfig()
    param_grid = [
        {"max_trade_notional": 40_000.0, "stop_loss_pct": 0.05, "max_position_notional": 200_000.0},
        {"max_trade_notional": 60_000.0, "stop_loss_pct": 0.06, "max_position_notional": 260_000.0},
        {"max_trade_notional": 85_000.0, "stop_loss_pct": 0.08, "max_position_notional": 350_000.0},
        {"max_trade_notional": 110_000.0, "stop_loss_pct": 0.10, "max_position_notional": 450_000.0},
        {"max_trade_notional": 140_000.0, "stop_loss_pct": 0.12, "max_position_notional": 600_000.0},
    ]

    grid_rows = []
    for i, g in enumerate(param_grid, start=1):
        cfg = replace(
            base,
            max_trade_notional=g["max_trade_notional"],
            stop_loss_pct=g["stop_loss_pct"],
            max_position_notional=g["max_position_notional"],
        )
        rep = run_backtest_from_csv(args.csv, seed=42, cfg=cfg)
        score = rep.total_return_pct - 0.35 * rep.max_drawdown_pct
        grid_rows.append(
            {
                "id": i,
                **g,
                "total_return_pct": rep.total_return_pct,
                "max_drawdown_pct": rep.max_drawdown_pct,
                "sharpe_like": rep.sharpe_like,
                "trades": rep.trade_count,
                "composite_score": score,
            }
        )

    grid_rows.sort(key=lambda x: x["composite_score"], reverse=True)
    best = grid_rows[0]

    with open(args.out_grid, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "rank",
                "id",
                "max_trade_notional",
                "stop_loss_pct",
                "max_position_notional",
                "total_return_pct",
                "max_drawdown_pct",
                "sharpe_like",
                "trades",
                "composite_score",
            ],
        )
        w.writeheader()
        for rnk, r in enumerate(grid_rows, start=1):
            w.writerow({"rank": rnk, **r})

    cfg_best = replace(
        base,
        max_trade_notional=best["max_trade_notional"],
        stop_loss_pct=best["stop_loss_pct"],
        max_position_notional=best["max_position_notional"],
    )

    total = count_rows(args.csv)
    wf_rows = []
    windows = [(7, 24 * 7), (14, 24 * 14), (30, 24 * 30)]
    for days, need in windows:
        if total < need:
            continue
        tmp = f"/tmp/wf_{days}d.csv"
        tail_csv(args.csv, tmp, need)
        rep = run_backtest_from_csv(tmp, seed=42, cfg=cfg_best)
        wf_rows.append(
            {
                "days": days,
                "rows": need,
                "total_return_pct": rep.total_return_pct,
                "max_drawdown_pct": rep.max_drawdown_pct,
                "sharpe_like": rep.sharpe_like,
                "trades": rep.trade_count,
            }
        )

    with open(args.out_wf, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=["days", "rows", "total_return_pct", "max_drawdown_pct", "sharpe_like", "trades"],
        )
        w.writeheader()
        for r in wf_rows:
            w.writerow(r)

    print("best_params", best)
    print("grid_out", args.out_grid)
    print("wf_out", args.out_wf)


if __name__ == "__main__":
    main()
