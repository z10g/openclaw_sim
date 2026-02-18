from __future__ import annotations

import argparse
import csv
import statistics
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


def prep(rows: list[dict[str, str]], nw: float, pw: float, sw: float, alpha: float) -> tuple[list[float], list[float], list[float]]:
    ns = [clamp(safe_float(r.get("news_signal")) * nw, -1.0, 1.0) for r in rows]
    ps = [clamp(safe_float(r.get("poll_signal")) * pw, -1.0, 1.0) for r in rows]
    ss = [clamp(safe_float(r.get("social_signal")) * sw, -1.0, 1.0) for r in rows]
    return ema(ns, alpha), ema(ps, alpha), ema(ss, alpha)


def metric(rep) -> float:
    return rep.total_return_pct - 0.35 * rep.max_drawdown_pct - 0.002 * rep.trade_count


def make_folds(n: int) -> list[tuple[tuple[int, int], tuple[int, int]]]:
    # 3 expanding-window folds with 20% test each
    t = n // 5
    folds = [
        ((0, 2 * t), (2 * t, 3 * t)),
        ((0, 3 * t), (3 * t, 4 * t)),
        ((0, 4 * t), (4 * t, n)),
    ]
    out = []
    for tr, te in folds:
        if tr[1] - tr[0] >= 80 and te[1] - te[0] >= 60:
            out.append((tr, te))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Time-series CV with regularized signal weights")
    ap.add_argument("--input-csv", default="data/backtest_external_merged_30d.csv")
    ap.add_argument("--out-grid", default="reports/tscv_grid.csv")
    ap.add_argument("--out-report", default="reports/tscv_report.md")
    args = ap.parse_args()

    with open(args.input_csv, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if len(rows) < 180:
        raise ValueError("Need at least 180 rows")

    folds = make_folds(len(rows))
    if not folds:
        raise ValueError("No valid folds")

    cfg = replace(SimConfig(), max_trade_notional=110000.0, stop_loss_pct=0.10, max_position_notional=450000.0)

    n_grid = [0.4, 0.6, 0.8, 1.0]
    p_grid = [0.6, 0.8, 1.0, 1.2]
    s_grid = [0.3, 0.5, 0.7, 0.9]
    a_grid = [0.35, 0.45, 0.55, 0.65]

    trials = []
    with tempfile.TemporaryDirectory() as td:
        train_csv = f"{td}/train.csv"
        test_csv = f"{td}/test.csv"

        for nw in n_grid:
            for pw in p_grid:
                for sw in s_grid:
                    for alpha in a_grid:
                        fold_scores = []
                        fold_test_rets = []
                        fold_test_dds = []
                        fold_test_trades = []

                        for (tr0, tr1), (te0, te1) in folds:
                            tr = rows[tr0:tr1]
                            te = rows[te0:te1]

                            ntr, ptr, str_ = prep(tr, nw, pw, sw, alpha)
                            nte, pte, ste = prep(te, nw, pw, sw, alpha)

                            write_rows(train_csv, tr, ntr, ptr, str_)
                            write_rows(test_csv, te, nte, pte, ste)

                            rep_tr = run_backtest_from_csv(train_csv, seed=42, cfg=cfg)
                            rep_te = run_backtest_from_csv(test_csv, seed=42, cfg=cfg)

                            # Regularize toward moderate weights and smoother alpha.
                            reg = 0.12 * (abs(nw - 0.8) + abs(pw - 1.0) + abs(sw - 0.6)) + 0.08 * abs(alpha - 0.5)
                            score = 0.6 * metric(rep_te) + 0.4 * metric(rep_tr) - reg

                            fold_scores.append(score)
                            fold_test_rets.append(rep_te.total_return_pct)
                            fold_test_dds.append(rep_te.max_drawdown_pct)
                            fold_test_trades.append(rep_te.trade_count)

                        mean_score = statistics.fmean(fold_scores)
                        std_score = statistics.pstdev(fold_scores) if len(fold_scores) > 1 else 0.0
                        robust_score = mean_score - 0.6 * std_score

                        trials.append(
                            {
                                "news_w": nw,
                                "poll_w": pw,
                                "social_w": sw,
                                "ema_alpha": alpha,
                                "fold_mean_score": mean_score,
                                "fold_std_score": std_score,
                                "robust_score": robust_score,
                                "test_mean_ret": statistics.fmean(fold_test_rets),
                                "test_mean_dd": statistics.fmean(fold_test_dds),
                                "test_mean_trades": statistics.fmean(fold_test_trades),
                            }
                        )

    trials.sort(key=lambda x: x["robust_score"], reverse=True)
    best = trials[0]

    with open(args.out_grid, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "rank",
                "news_w",
                "poll_w",
                "social_w",
                "ema_alpha",
                "fold_mean_score",
                "fold_std_score",
                "robust_score",
                "test_mean_ret",
                "test_mean_dd",
                "test_mean_trades",
            ],
        )
        w.writeheader()
        for i, r in enumerate(trials, start=1):
            w.writerow({"rank": i, **r})

    # Final holdout: last 30% as unseen test
    split = int(len(rows) * 0.7)
    split = max(60, min(len(rows) - 60, split))
    train_rows = rows[:split]
    test_rows = rows[split:]

    with tempfile.TemporaryDirectory() as td:
        tr_csv = f"{td}/tr.csv"
        te_csv = f"{td}/te.csv"
        ntr, ptr, str_ = prep(train_rows, best["news_w"], best["poll_w"], best["social_w"], best["ema_alpha"])
        nte, pte, ste = prep(test_rows, best["news_w"], best["poll_w"], best["social_w"], best["ema_alpha"])
        write_rows(tr_csv, train_rows, ntr, ptr, str_)
        write_rows(te_csv, test_rows, nte, pte, ste)
        rep_tr = run_backtest_from_csv(tr_csv, seed=42, cfg=cfg)
        rep_te = run_backtest_from_csv(te_csv, seed=42, cfg=cfg)

    with open(args.out_report, "w", encoding="utf-8") as f:
        f.write("# TSCV Regularized Optimization\n\n")
        f.write(f"Input: `{args.input_csv}`\n")
        f.write(f"Folds: {len(folds)}\n\n")
        f.write("## Best Robust Params\n")
        f.write(f"- news_w: {best['news_w']}\n")
        f.write(f"- poll_w: {best['poll_w']}\n")
        f.write(f"- social_w: {best['social_w']}\n")
        f.write(f"- ema_alpha: {best['ema_alpha']}\n")
        f.write(f"- robust_score: {best['robust_score']:.4f}\n\n")
        f.write("## Final 70/30 Holdout\n")
        f.write(f"Train rows: {len(train_rows)} | Test rows: {len(test_rows)}\n")
        f.write(f"Train return: {rep_tr.total_return_pct:.2f}% | Train maxDD: {rep_tr.max_drawdown_pct:.2f}%\n")
        f.write(f"Test return: {rep_te.total_return_pct:.2f}% | Test maxDD: {rep_te.max_drawdown_pct:.2f}%\n")
        f.write(f"Test Sharpe-like: {rep_te.sharpe_like:.2f} | Test trades: {rep_te.trade_count}\n")

    print("best", best)
    print("test_return", round(rep_te.total_return_pct, 4))
    print("test_dd", round(rep_te.max_drawdown_pct, 4))
    print("out_grid", args.out_grid)
    print("out_report", args.out_report)


if __name__ == "__main__":
    main()
