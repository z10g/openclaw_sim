from __future__ import annotations

import argparse
import csv
import itertools
import os
import tempfile
import time
from dataclasses import dataclass

import requests

from openclaw_sim.config import SimConfig
from openclaw_sim.engine.backtest import run_backtest_from_csv


@dataclass
class Mkt:
    rank: int
    question: str
    token: str


def read_markets(path: str, top_n: int) -> list[Mkt]:
    out: list[Mkt] = []
    with open(path, "r", encoding="utf-8") as f:
        r = csv.DictReader(f)
        for row in r:
            rank = int(row["rank"])
            if rank <= top_n:
                out.append(Mkt(rank=rank, question=row["question"], token=row["yes_token"]))
    return out


def fetch_hist(session: requests.Session, token: str, start: int) -> list[tuple[int, float]]:
    u = "https://clob.polymarket.com/prices-history"
    resp = session.get(u, params={"market": token, "interval": "max"}, timeout=60)
    resp.raise_for_status()
    hist = resp.json().get("history", [])
    out: list[tuple[int, float]] = []
    for x in hist:
        t = int(x.get("t", 0))
        p = float(x.get("p", 0.0))
        if t >= start and 0 <= p <= 1:
            out.append((t, p))
    out.sort(key=lambda z: z[0])
    return out


def ff(history: list[tuple[int, float]], grid: list[int]) -> list[float | None]:
    out: list[float | None] = []
    i = 0
    last: float | None = None
    for t in grid:
        while i < len(history) and history[i][0] <= t:
            last = history[i][1]
            i += 1
        out.append(last)
    return out


def build_pair_csv(a: list[float | None], b: list[float | None], grid: list[int], path: str) -> int:
    n = 0
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ts", "election_yes", "policy_yes"])
        for t, va, vb in zip(grid, a, b):
            if va is None or vb is None:
                continue
            w.writerow([t, va, vb])
            n += 1
    return n


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--scores", default="data/market_scores.csv")
    p.add_argument("--top-n", type=int, default=12)
    p.add_argument("--out", default="reports/pair_backtest_ranking.csv")
    args = p.parse_args()

    mkts = read_markets(args.scores, args.top_n)
    now = int(time.time())
    start = now - 30 * 24 * 3600
    grid = list(range(start, now + 1, 3600))

    s = requests.Session()
    series: dict[str, list[float | None]] = {}
    for m in mkts:
        try:
            h = fetch_hist(s, m.token, start)
            if len(h) < 48:
                continue
            series[m.token] = ff(h, grid)
        except Exception:
            continue

    rows = []
    cfg = SimConfig()
    with tempfile.TemporaryDirectory() as td:
        for a, b in itertools.combinations(mkts, 2):
            if a.token not in series or b.token not in series:
                continue
            csv_path = os.path.join(td, "pair.csv")
            points = build_pair_csv(series[a.token], series[b.token], grid, csv_path)
            if points < 120:
                continue
            rep = run_backtest_from_csv(csv_path=csv_path, seed=42, cfg=cfg)
            rows.append(
                {
                    "market_a": a.question,
                    "market_b": b.question,
                    "points": points,
                    "total_return_pct": rep.total_return_pct,
                    "max_drawdown_pct": rep.max_drawdown_pct,
                    "sharpe_like": rep.sharpe_like,
                    "trades": rep.trade_count,
                }
            )

    rows.sort(key=lambda x: x["total_return_pct"], reverse=True)

    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "rank",
                "market_a",
                "market_b",
                "points",
                "total_return_pct",
                "max_drawdown_pct",
                "sharpe_like",
                "trades",
            ],
        )
        w.writeheader()
        for i, r in enumerate(rows, start=1):
            r2 = {"rank": i, **r}
            w.writerow(r2)

    print(f"pairs_tested={len(rows)}")
    print(f"output={args.out}")
    for i, r in enumerate(rows[:10], start=1):
        print(
            f"{i}. ret={r['total_return_pct']:.2f}% dd={r['max_drawdown_pct']:.2f}% "
            f"trades={r['trades']} | A={r['market_a'][:46]} | B={r['market_b'][:46]}"
        )


if __name__ == "__main__":
    main()
