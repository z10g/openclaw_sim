from __future__ import annotations

import argparse
import csv
import statistics
import tempfile

from openclaw_sim.config import SimConfig
from openclaw_sim.engine.backtest import run_backtest_from_csv


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def ema(vals: list[float], alpha: float) -> list[float]:
    if not vals:
        return []
    out = [vals[0]]
    for i in range(1, len(vals)):
        out.append(alpha * vals[i] + (1.0 - alpha) * out[-1])
    return out


def write_rows(path: str, rows: list[dict[str, str]], nw: float, pw: float, sw: float, alpha: float) -> None:
    ns = [clamp(float(r["news_signal"]) * nw, -1.0, 1.0) for r in rows]
    ps = [clamp(float(r["poll_signal"]) * pw, -1.0, 1.0) for r in rows]
    ss = [clamp(float(r["social_signal"]) * sw, -1.0, 1.0) for r in rows]
    n2, p2, s2 = ema(ns, alpha), ema(ps, alpha), ema(ss, alpha)

    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ts", "election_yes", "policy_yes", "news_signal", "poll_signal", "social_signal"])
        for i, r in enumerate(rows):
            w.writerow([r["ts"], r["election_yes"], r["policy_yes"], f"{n2[i]:.6f}", f"{p2[i]:.6f}", f"{s2[i]:.6f}"])


def score(rep) -> float:
    return rep.total_return_pct - 0.35 * rep.max_drawdown_pct - 0.002 * rep.trade_count


def main() -> None:
    p = argparse.ArgumentParser(description="Weekly walk-forward OOS validation")
    p.add_argument("--input-csv", default="data/backtest_external_merged_30d.csv")
    p.add_argument("--output-csv", default="reports/weekly_walk_oos.csv")
    p.add_argument("--output-md", default="reports/weekly_walk_oos.md")
    args = p.parse_args()

    with open(args.input_csv, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    n = len(rows)
    if n < 24 * 14:
        raise ValueError("Need at least 14d of hourly rows")

    # Fixed strategy risk params from current best structure.
    cfg = SimConfig(max_trade_notional=110000.0, stop_loss_pct=0.10, max_position_notional=450000.0)

    # Weight candidates from prior TSCV top area.
    candidates = [
        (0.8, 0.6, 0.5, 0.35),
        (1.0, 0.6, 0.5, 0.35),
        (0.6, 0.6, 0.7, 0.35),
        (0.4, 0.8, 0.3, 0.35),
        (0.4, 0.6, 0.9, 0.35),
    ]

    # Rolling scheme: train 14d, test 7d, step 7d.
    train_len = 24 * 14
    test_len = 24 * 7
    step = 24 * 7

    walk_rows = []
    with tempfile.TemporaryDirectory() as td:
        train_csv = f"{td}/train.csv"
        test_csv = f"{td}/test.csv"

        start = 0
        window_id = 0
        while start + train_len + test_len <= n:
            window_id += 1
            tr = rows[start : start + train_len]
            te = rows[start + train_len : start + train_len + test_len]

            best_cand = None
            best_train_score = -10**9
            best_train_ret = 0.0
            best_train_dd = 0.0

            for nw, pw, sw, alpha in candidates:
                write_rows(train_csv, tr, nw, pw, sw, alpha)
                rep_tr = run_backtest_from_csv(train_csv, seed=42, cfg=cfg)
                sc = score(rep_tr)
                if sc > best_train_score:
                    best_train_score = sc
                    best_cand = (nw, pw, sw, alpha)
                    best_train_ret = rep_tr.total_return_pct
                    best_train_dd = rep_tr.max_drawdown_pct

            assert best_cand is not None
            nw, pw, sw, alpha = best_cand
            write_rows(test_csv, te, nw, pw, sw, alpha)
            rep_te = run_backtest_from_csv(test_csv, seed=42, cfg=cfg)

            walk_rows.append(
                {
                    "window": window_id,
                    "train_start_idx": start,
                    "train_end_idx": start + train_len - 1,
                    "test_start_idx": start + train_len,
                    "test_end_idx": start + train_len + test_len - 1,
                    "news_w": nw,
                    "poll_w": pw,
                    "social_w": sw,
                    "ema_alpha": alpha,
                    "train_return_pct": best_train_ret,
                    "train_dd_pct": best_train_dd,
                    "test_return_pct": rep_te.total_return_pct,
                    "test_dd_pct": rep_te.max_drawdown_pct,
                    "test_sharpe_like": rep_te.sharpe_like,
                    "test_trades": rep_te.trade_count,
                }
            )

            start += step

    with open(args.output_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "window",
                "train_start_idx",
                "train_end_idx",
                "test_start_idx",
                "test_end_idx",
                "news_w",
                "poll_w",
                "social_w",
                "ema_alpha",
                "train_return_pct",
                "train_dd_pct",
                "test_return_pct",
                "test_dd_pct",
                "test_sharpe_like",
                "test_trades",
            ],
        )
        w.writeheader()
        w.writerows(walk_rows)

    test_rets = [r["test_return_pct"] for r in walk_rows]
    test_dds = [r["test_dd_pct"] for r in walk_rows]
    pos_ratio = sum(1 for x in test_rets if x > 0) / len(test_rets) if test_rets else 0.0

    with open(args.output_md, "w", encoding="utf-8") as f:
        f.write("# Weekly Walk-Forward OOS\n\n")
        f.write(f"Input: `{args.input_csv}`\n")
        f.write(f"Windows: {len(walk_rows)}\n\n")
        f.write(f"Mean test return: {statistics.fmean(test_rets):.2f}%\n")
        f.write(f"Median test return: {statistics.median(test_rets):.2f}%\n")
        f.write(f"Positive-window ratio: {pos_ratio*100:.1f}%\n")
        f.write(f"Mean test maxDD: {statistics.fmean(test_dds):.2f}%\n\n")
        f.write("## Per-window test return\n")
        for r in walk_rows:
            f.write(
                f"- window {r['window']}: return {r['test_return_pct']:.2f}%, maxDD {r['test_dd_pct']:.2f}%, "
                f"weights ({r['news_w']},{r['poll_w']},{r['social_w']},{r['ema_alpha']})\n"
            )

    print(f"windows={len(walk_rows)}")
    print(f"mean_test_return={statistics.fmean(test_rets):.4f}")
    print(f"positive_ratio={pos_ratio:.4f}")
    print(f"output_csv={args.output_csv}")
    print(f"output_md={args.output_md}")


if __name__ == "__main__":
    main()
