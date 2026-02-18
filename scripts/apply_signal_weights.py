from __future__ import annotations

import argparse
import csv


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def ema(vals: list[float], alpha: float) -> list[float]:
    if not vals:
        return []
    out = [vals[0]]
    for i in range(1, len(vals)):
        out.append(alpha * vals[i] + (1.0 - alpha) * out[-1])
    return out


def main() -> None:
    p = argparse.ArgumentParser(description="Apply signal weights + EMA smoothing to merged feature csv")
    p.add_argument("--input-csv", required=True)
    p.add_argument("--output-csv", required=True)
    p.add_argument("--news-w", type=float, required=True)
    p.add_argument("--poll-w", type=float, required=True)
    p.add_argument("--social-w", type=float, required=True)
    p.add_argument("--ema-alpha", type=float, required=True)
    args = p.parse_args()

    with open(args.input_csv, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    ns = [clamp(float(r["news_signal"]) * args.news_w, -1.0, 1.0) for r in rows]
    ps = [clamp(float(r["poll_signal"]) * args.poll_w, -1.0, 1.0) for r in rows]
    ss = [clamp(float(r["social_signal"]) * args.social_w, -1.0, 1.0) for r in rows]

    n2, p2, s2 = ema(ns, args.ema_alpha), ema(ps, args.ema_alpha), ema(ss, args.ema_alpha)

    with open(args.output_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ts", "election_yes", "policy_yes", "news_signal", "poll_signal", "social_signal"])
        for i, r in enumerate(rows):
            w.writerow([r["ts"], r["election_yes"], r["policy_yes"], f"{n2[i]:.6f}", f"{p2[i]:.6f}", f"{s2[i]:.6f}"])

    print(f"rows={len(rows)}")
    print(f"output={args.output_csv}")


if __name__ == "__main__":
    main()
