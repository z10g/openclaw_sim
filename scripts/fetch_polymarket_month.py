from __future__ import annotations

import argparse
import csv
import time
from dataclasses import dataclass

import requests


@dataclass(frozen=True)
class MarketSpec:
    name: str
    token_id: str


def fetch_history(token_id: str) -> list[tuple[int, float]]:
    url = f"https://clob.polymarket.com/prices-history?market={token_id}&interval=max"
    resp = requests.get(url, timeout=60)
    resp.raise_for_status()
    data = resp.json().get("history", [])
    out: list[tuple[int, float]] = []
    for x in data:
        t = int(x["t"])
        p = float(x["p"])
        if 0.0 <= p <= 1.0:
            out.append((t, p))
    out.sort(key=lambda z: z[0])
    return out


def forward_fill_series(history: list[tuple[int, float]], ts_grid: list[int]) -> list[float | None]:
    result: list[float | None] = []
    idx = 0
    last: float | None = None
    n = len(history)
    for t in ts_grid:
        while idx < n and history[idx][0] <= t:
            last = history[idx][1]
            idx += 1
        result.append(last)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch last-30d Polymarket prices to CSV")
    parser.add_argument("--output", required=True, help="output CSV path")
    parser.add_argument("--hours", type=int, default=24 * 30, help="lookback hours")
    parser.add_argument("--step-sec", type=int, default=3600, help="resample step in seconds")
    args = parser.parse_args()

    # Two high-volume, same-theme markets (Yes token IDs)
    markets = [
        MarketSpec(
            name="deport_250k_500k_yes",
            token_id="13244681086321087932946246027856416106585284024824496763706748621681543444582",
        ),
        MarketSpec(
            name="deport_750k_or_more_yes",
            token_id="97449340182256366014320155718265676486703217567849039806162053075113517266910",
        ),
    ]

    now = int(time.time())
    start = now - args.hours * 3600

    histories: dict[str, list[tuple[int, float]]] = {}
    for m in markets:
        raw = fetch_history(m.token_id)
        histories[m.name] = [(t, p) for (t, p) in raw if t >= start]
        if not histories[m.name]:
            raise RuntimeError(f"No history in lookback window for {m.name}")

    ts_grid = list(range(start, now + 1, args.step_sec))
    a = forward_fill_series(histories[markets[0].name], ts_grid)
    b = forward_fill_series(histories[markets[1].name], ts_grid)

    rows: list[tuple[int, float, float]] = []
    for t, ap, bp in zip(ts_grid, a, b):
        if ap is None or bp is None:
            continue
        rows.append((t, float(ap), float(bp)))

    if len(rows) < 24:
        raise RuntimeError("Too few aligned rows after resampling")

    with open(args.output, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["ts", "election_yes", "policy_yes"])
        writer.writerows(rows)

    print(f"wrote {len(rows)} rows to {args.output}")
    for m in markets:
        print(f"market: {m.name} token_id={m.token_id}")


if __name__ == "__main__":
    main()
