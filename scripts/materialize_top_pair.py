from __future__ import annotations

import argparse
import csv
import time

import requests


def main() -> None:
    p = argparse.ArgumentParser(description="Materialize top-ranked pair into aligned 30d hourly csv")
    p.add_argument("--pair-ranking", default="reports/pair_backtest_ranking_latest.csv")
    p.add_argument("--scores", default="data/market_scores.csv")
    p.add_argument("--output-csv", default="data/backtest_input_top_pair_latest.csv")
    p.add_argument("--output-md", default="reports/top_pair_latest.md")
    args = p.parse_args()

    with open(args.pair_ranking, "r", encoding="utf-8") as f:
        top = next(csv.DictReader(f))
    qa = top["market_a"]
    qb = top["market_b"]

    q2tok: dict[str, str] = {}
    with open(args.scores, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            q2tok[r["question"]] = r["yes_token"]

    ta = q2tok.get(qa)
    tb = q2tok.get(qb)
    if not ta or not tb:
        raise RuntimeError("Top pair question not found in market scores")

    now = int(time.time())
    start = now - 30 * 24 * 3600
    grid = list(range(start, now + 1, 3600))

    s = requests.Session()

    def hist(tok: str) -> list[tuple[int, float]]:
        payload = s.get(
            "https://clob.polymarket.com/prices-history",
            params={"market": tok, "interval": "max"},
            timeout=60,
        ).json()
        h = payload.get("history", [])
        out = [(int(x["t"]), float(x["p"])) for x in h if int(x["t"]) >= start]
        out.sort()
        return out

    def ff(h: list[tuple[int, float]]) -> list[float | None]:
        out: list[float | None] = []
        i = 0
        last: float | None = None
        for t in grid:
            while i < len(h) and h[i][0] <= t:
                last = h[i][1]
                i += 1
            out.append(last)
        return out

    ha, hb = hist(ta), hist(tb)
    a, b = ff(ha), ff(hb)

    rows: list[tuple[int, float, float]] = []
    for t, va, vb in zip(grid, a, b):
        if va is None or vb is None:
            continue
        rows.append((t, va, vb))

    with open(args.output_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ts", "election_yes", "policy_yes"])
        w.writerows(rows)

    with open(args.output_md, "w", encoding="utf-8") as f:
        f.write("# Top Pair Materialization\n\n")
        f.write(f"Market A: {qa}\n")
        f.write(f"Market B: {qb}\n")
        f.write(f"Token A: {ta}\n")
        f.write(f"Token B: {tb}\n")
        f.write(f"Rows: {len(rows)}\n")

    print(f"market_a={qa}")
    print(f"market_b={qb}")
    print(f"rows={len(rows)}")
    print(f"output={args.output_csv}")


if __name__ == "__main__":
    main()
