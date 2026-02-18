from __future__ import annotations

import argparse
import csv
import math
import time
from dataclasses import dataclass

import requests

CLOB_HISTORY = "https://clob.polymarket.com/prices-history"


@dataclass
class MarketRow:
    rank: int
    question: str
    token: str
    total_score: float
    spread_bps: float


def read_scored(path: str, top_n: int) -> list[MarketRow]:
    rows: list[MarketRow] = []
    with open(path, "r", encoding="utf-8") as f:
        r = csv.DictReader(f)
        for row in r:
            rank = int(row["rank"])
            if rank > top_n:
                continue
            rows.append(
                MarketRow(
                    rank=rank,
                    question=row["question"],
                    token=row["yes_token"],
                    total_score=float(row["total_score"]),
                    spread_bps=float(row["spread_bps"]),
                )
            )
    if len(rows) < 2:
        raise RuntimeError("Need at least two scored markets")
    return rows


def fetch_history(session: requests.Session, token: str, start_ts: int) -> list[tuple[int, float]]:
    resp = session.get(CLOB_HISTORY, params={"market": token, "interval": "max"}, timeout=60)
    resp.raise_for_status()
    hist = resp.json().get("history", [])
    out: list[tuple[int, float]] = []
    for x in hist:
        t = int(x.get("t", 0))
        p = float(x.get("p", 0.0))
        if t >= start_ts and 0.0 <= p <= 1.0:
            out.append((t, p))
    out.sort(key=lambda z: z[0])
    return out


def forward_fill(history: list[tuple[int, float]], grid: list[int]) -> list[float | None]:
    out: list[float | None] = []
    i = 0
    last: float | None = None
    for t in grid:
        while i < len(history) and history[i][0] <= t:
            last = history[i][1]
            i += 1
        out.append(last)
    return out


def returns(px: list[float]) -> list[float]:
    r: list[float] = []
    for i in range(1, len(px)):
        prev = px[i - 1]
        cur = px[i]
        if prev <= 0:
            r.append(0.0)
        else:
            r.append((cur - prev) / prev)
    return r


def pearson(xs: list[float], ys: list[float]) -> float:
    if len(xs) != len(ys) or len(xs) < 24:
        return 0.0
    mx = sum(xs) / len(xs)
    my = sum(ys) / len(ys)
    xv = [x - mx for x in xs]
    yv = [y - my for y in ys]
    sx = math.sqrt(sum(v * v for v in xv))
    sy = math.sqrt(sum(v * v for v in yv))
    if sx == 0.0 or sy == 0.0:
        return 0.0
    return sum(a * b for a, b in zip(xv, yv)) / (sx * sy)


def main() -> None:
    p = argparse.ArgumentParser(description="Build aligned 30d backtest input from scored markets")
    p.add_argument("--scores", default="data/market_scores.csv")
    p.add_argument("--top-n", type=int, default=12)
    p.add_argument("--output-csv", default="data/backtest_input_30d.csv")
    p.add_argument("--output-md", default="reports/pair_selection.md")
    args = p.parse_args()

    now = int(time.time())
    start = now - 30 * 24 * 3600
    grid = list(range(start, now + 1, 3600))

    markets = read_scored(args.scores, args.top_n)
    session = requests.Session()

    series: dict[str, list[float | None]] = {}
    meta: dict[str, MarketRow] = {m.token: m for m in markets}

    for m in markets:
        h = fetch_history(session, m.token, start)
        if len(h) < 48:
            continue
        ff = forward_fill(h, grid)
        usable = sum(1 for v in ff if v is not None)
        if usable < 120:
            continue
        series[m.token] = ff

    tokens = list(series.keys())
    if len(tokens) < 2:
        raise RuntimeError("Not enough usable markets after alignment")

    best = None
    best_score = -1e9
    for i in range(len(tokens)):
        for j in range(i + 1, len(tokens)):
            a = tokens[i]
            b = tokens[j]
            aligned_a: list[float] = []
            aligned_b: list[float] = []
            for va, vb in zip(series[a], series[b]):
                if va is None or vb is None:
                    continue
                aligned_a.append(va)
                aligned_b.append(vb)
            if len(aligned_a) < 120:
                continue
            ra = returns(aligned_a)
            rb = returns(aligned_b)
            n = min(len(ra), len(rb))
            if n < 48:
                continue
            corr = abs(pearson(ra[-n:], rb[-n:]))
            qa = meta[a]
            qb = meta[b]
            pair_score = (
                0.50 * corr
                + 0.35 * ((qa.total_score + qb.total_score) / 200.0)
                - 0.15 * ((qa.spread_bps + qb.spread_bps) / 20_000.0)
            )
            if pair_score > best_score:
                best_score = pair_score
                best = (a, b, corr)

    if best is None:
        raise RuntimeError("No pair selected")

    ta, tb, corr = best
    rows: list[tuple[int, float, float]] = []
    for t, va, vb in zip(grid, series[ta], series[tb]):
        if va is None or vb is None:
            continue
        rows.append((t, va, vb))

    with open(args.output_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ts", "election_yes", "policy_yes"])
        w.writerows(rows)

    with open(args.output_md, "w", encoding="utf-8") as f:
        f.write("# Pair Selection for Backtest\n\n")
        f.write(f"Generated at UTC: {time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(now))}\n\n")
        f.write(f"Selected A: {meta[ta].question}\n")
        f.write(f"Selected B: {meta[tb].question}\n")
        f.write(f"Abs correlation (hourly returns, 30d): {corr:.4f}\n")
        f.write(f"Pair composite score: {best_score:.4f}\n")

    print(f"selected_a={meta[ta].question}")
    print(f"selected_b={meta[tb].question}")
    print(f"abs_corr={corr:.4f}")
    print(f"rows={len(rows)}")
    print(f"output_csv={args.output_csv}")


if __name__ == "__main__":
    main()
