from __future__ import annotations

import argparse
import csv
import tempfile
from dataclasses import replace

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


def ema(vals: list[float], alpha: float) -> list[float]:
    if not vals:
        return []
    out = [vals[0]]
    for i in range(1, len(vals)):
        out.append(alpha * vals[i] + (1.0 - alpha) * out[-1])
    return out


def write_rows(path: str, rows: list[dict[str, str]], n2: list[float], p2: list[float], s2: list[float]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ts", "election_yes", "policy_yes", "news_signal", "poll_signal", "social_signal"])
        for i, r in enumerate(rows):
            w.writerow([r["ts"], r["election_yes"], r["policy_yes"], f"{n2[i]:.6f}", f"{p2[i]:.6f}", f"{s2[i]:.6f}"])


def main() -> None:
    p = argparse.ArgumentParser(description="Calibrate signal weights on train split and evaluate on test split")
    p.add_argument("--input-csv", default="data/backtest_external_merged_30d.csv")
    p.add_argument("--train-ratio", type=float, default=0.7)
    p.add_argument("--out-report", default="reports/oos_validation.md")
    p.add_argument("--out-detail", default="reports/oos_grid.csv")
    args = p.parse_args()

    with open(args.input_csv, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if len(rows) < 120:
        raise ValueError("input csv too short")

    split = int(len(rows) * args.train_ratio)
    split = max(60, min(len(rows) - 60, split))
    train_rows = rows[:split]
    test_rows = rows[split:]

    cfg = replace(SimConfig(), max_trade_notional=110000.0, stop_loss_pct=0.10, max_position_notional=450000.0)

    n_grid = [0.4, 0.7, 1.0, 1.3]
    p_grid = [0.4, 0.7, 1.0, 1.3]
    s_grid = [0.3, 0.6, 1.0]
    a_grid = [0.35, 0.55, 0.75]

    def prep(subrows: list[dict[str, str]], nw: float, pw: float, sw: float, alpha: float) -> tuple[list[float], list[float], list[float]]:
        ns = [clamp(safe_float(r.get("news_signal")) * nw, -1.0, 1.0) for r in subrows]
        ps = [clamp(safe_float(r.get("poll_signal")) * pw, -1.0, 1.0) for r in subrows]
        ss = [clamp(safe_float(r.get("social_signal")) * sw, -1.0, 1.0) for r in subrows]
        return ema(ns, alpha), ema(ps, alpha), ema(ss, alpha)

    trials = []
    with tempfile.TemporaryDirectory() as td:
        train_csv = f"{td}/train.csv"
        for nw in n_grid:
            for pw in p_grid:
                for sw in s_grid:
                    for alpha in a_grid:
                        n2, p2, s2 = prep(train_rows, nw, pw, sw, alpha)
                        write_rows(train_csv, train_rows, n2, p2, s2)
                        rep = run_backtest_from_csv(train_csv, seed=42, cfg=cfg)
                        score = rep.total_return_pct - 0.35 * rep.max_drawdown_pct - 0.002 * rep.trade_count
                        trials.append(
                            {
                                "news_w": nw,
                                "poll_w": pw,
                                "social_w": sw,
                                "ema_alpha": alpha,
                                "train_ret": rep.total_return_pct,
                                "train_dd": rep.max_drawdown_pct,
                                "train_sharpe": rep.sharpe_like,
                                "train_trades": rep.trade_count,
                                "score": score,
                            }
                        )

        trials.sort(key=lambda x: x["score"], reverse=True)
        best = trials[0]

        train_csv = f"{td}/best_train.csv"
        test_csv = f"{td}/best_test.csv"

        ntr, ptr, str_ = prep(train_rows, best["news_w"], best["poll_w"], best["social_w"], best["ema_alpha"])
        nte, pte, ste = prep(test_rows, best["news_w"], best["poll_w"], best["social_w"], best["ema_alpha"])

        write_rows(train_csv, train_rows, ntr, ptr, str_)
        write_rows(test_csv, test_rows, nte, pte, ste)

        rep_train = run_backtest_from_csv(train_csv, seed=42, cfg=cfg)
        rep_test = run_backtest_from_csv(test_csv, seed=42, cfg=cfg)

    with open(args.out_detail, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=["rank", "news_w", "poll_w", "social_w", "ema_alpha", "train_ret", "train_dd", "train_sharpe", "train_trades", "score"],
        )
        w.writeheader()
        for i, r in enumerate(trials, start=1):
            w.writerow({"rank": i, **r})

    with open(args.out_report, "w", encoding="utf-8") as f:
        f.write("# Out-of-Sample Validation\n\n")
        f.write(f"Input: `{args.input_csv}`\n")
        f.write(f"Train rows: {len(train_rows)} | Test rows: {len(test_rows)}\n\n")
        f.write("## Best Weights (selected on train)\n")
        f.write(f"- news_w: {best['news_w']}\n")
        f.write(f"- poll_w: {best['poll_w']}\n")
        f.write(f"- social_w: {best['social_w']}\n")
        f.write(f"- ema_alpha: {best['ema_alpha']}\n\n")
        f.write("## Train Backtest\n")
        f.write(f"- return: {rep_train.total_return_pct:.2f}%\n")
        f.write(f"- max_drawdown: {rep_train.max_drawdown_pct:.2f}%\n")
        f.write(f"- sharpe_like: {rep_train.sharpe_like:.2f}\n")
        f.write(f"- trades: {rep_train.trade_count}\n\n")
        f.write("## Test Backtest (OOS)\n")
        f.write(f"- return: {rep_test.total_return_pct:.2f}%\n")
        f.write(f"- max_drawdown: {rep_test.max_drawdown_pct:.2f}%\n")
        f.write(f"- sharpe_like: {rep_test.sharpe_like:.2f}\n")
        f.write(f"- trades: {rep_test.trade_count}\n")

    print("best", best)
    print("train_rows", len(train_rows), "test_rows", len(test_rows))
    print("oos_return_pct", round(rep_test.total_return_pct, 4))
    print("report", args.out_report)


if __name__ == "__main__":
    main()
