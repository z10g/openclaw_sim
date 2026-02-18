from __future__ import annotations

import argparse
import csv
import tempfile

from openclaw_sim.config import SimConfig
from openclaw_sim.engine.backtest import run_backtest_from_csv


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def safe_float(x: str | None, default: float = 0.0) -> float:
    if x is None or x == "":
        return default
    try:
        return float(x)
    except ValueError:
        return default


def scale_with_ema(vals: list[float], alpha: float) -> list[float]:
    if not vals:
        return []
    out = [vals[0]]
    for i in range(1, len(vals)):
        out.append(alpha * vals[i] + (1.0 - alpha) * out[-1])
    return out


def main() -> None:
    p = argparse.ArgumentParser(description="Grid-search signal weights for CSV backtest")
    p.add_argument("--input-csv", required=True)
    p.add_argument("--output-csv", default="reports/signal_weight_grid.csv")
    args = p.parse_args()

    with open(args.input_csv, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    needed = {"ts", "election_yes", "policy_yes", "news_signal", "poll_signal", "social_signal"}
    if not needed.issubset(set(rows[0].keys() if rows else [])):
        raise ValueError("input csv needs ts,election_yes,policy_yes,news_signal,poll_signal,social_signal")

    ts = [int(r["ts"]) for r in rows]
    ea = [float(r["election_yes"]) for r in rows]
    pb = [float(r["policy_yes"]) for r in rows]
    ns = [safe_float(r.get("news_signal")) for r in rows]
    ps = [safe_float(r.get("poll_signal")) for r in rows]
    ss = [safe_float(r.get("social_signal")) for r in rows]

    cfg = SimConfig(max_trade_notional=110000.0, stop_loss_pct=0.10, max_position_notional=450000.0)

    n_grid = [0.4, 0.7, 1.0, 1.3]
    p_grid = [0.4, 0.7, 1.0, 1.3]
    s_grid = [0.3, 0.6, 1.0]
    a_grid = [0.35, 0.55, 0.75]

    results = []

    with tempfile.TemporaryDirectory() as td:
        tmp = f"{td}/tmp.csv"
        for nw in n_grid:
            for pw in p_grid:
                for sw in s_grid:
                    for alpha in a_grid:
                        n2 = scale_with_ema([clamp(x * nw, -1.0, 1.0) for x in ns], alpha)
                        p2 = scale_with_ema([clamp(x * pw, -1.0, 1.0) for x in ps], alpha)
                        s2 = scale_with_ema([clamp(x * sw, -1.0, 1.0) for x in ss], alpha)

                        with open(tmp, "w", newline="", encoding="utf-8") as f:
                            w = csv.writer(f)
                            w.writerow(["ts", "election_yes", "policy_yes", "news_signal", "poll_signal", "social_signal"])
                            for i in range(len(ts)):
                                w.writerow([ts[i], ea[i], pb[i], n2[i], p2[i], s2[i]])

                        rep = run_backtest_from_csv(tmp, seed=42, cfg=cfg)
                        score = rep.total_return_pct - 0.35 * rep.max_drawdown_pct - 0.002 * rep.trade_count
                        results.append(
                            {
                                "news_w": nw,
                                "poll_w": pw,
                                "social_w": sw,
                                "ema_alpha": alpha,
                                "total_return_pct": rep.total_return_pct,
                                "max_drawdown_pct": rep.max_drawdown_pct,
                                "sharpe_like": rep.sharpe_like,
                                "trades": rep.trade_count,
                                "score": score,
                            }
                        )

    results.sort(key=lambda x: x["score"], reverse=True)

    with open(args.output_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "rank",
                "news_w",
                "poll_w",
                "social_w",
                "ema_alpha",
                "total_return_pct",
                "max_drawdown_pct",
                "sharpe_like",
                "trades",
                "score",
            ],
        )
        w.writeheader()
        for i, r in enumerate(results, start=1):
            w.writerow({"rank": i, **r})

    best = results[0]
    print("best", best)
    print("output", args.output_csv)


if __name__ == "__main__":
    main()
