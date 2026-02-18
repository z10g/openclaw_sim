from __future__ import annotations

import argparse
import csv
import math
import statistics
import time


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def safe_float(raw: str | None, default: float = 0.0) -> float:
    if raw is None or raw == "":
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def rolling_z(values: list[float], window: int) -> list[float]:
    out: list[float] = []
    for i in range(len(values)):
        s = max(0, i - window + 1)
        seg = values[s : i + 1]
        if len(seg) < 3:
            out.append(0.0)
            continue
        mu = statistics.fmean(seg)
        var = statistics.fmean([(x - mu) ** 2 for x in seg])
        sd = math.sqrt(var)
        if sd == 0:
            out.append(0.0)
        else:
            out.append((values[i] - mu) / sd)
    return out


def returns(px: list[float]) -> list[float]:
    out = [0.0]
    for i in range(1, len(px)):
        prev = px[i - 1]
        cur = px[i]
        out.append((cur - prev) / prev if prev > 0 else 0.0)
    return out


def load_external_signals(path: str) -> dict[int, tuple[float, float, float]]:
    out: dict[int, tuple[float, float, float]] = {}
    with open(path, "r", encoding="utf-8") as f:
        r = csv.DictReader(f)
        required = {"ts", "news_signal", "poll_signal", "social_signal"}
        if not required.issubset(set(r.fieldnames or [])):
            raise ValueError("external signal csv must contain ts,news_signal,poll_signal,social_signal")
        for row in r:
            ts = int(row["ts"])
            out[ts] = (
                clamp(safe_float(row.get("news_signal")), -1.0, 1.0),
                clamp(safe_float(row.get("poll_signal")), -1.0, 1.0),
                clamp(safe_float(row.get("social_signal")), -1.0, 1.0),
            )
    return out


def main() -> None:
    p = argparse.ArgumentParser(description="Build signal-enriched feature table for backtest")
    p.add_argument("--price-csv", default="data/backtest_input_bestpair_30d.csv")
    p.add_argument("--external-signal-csv", default="", help="optional: ts,news_signal,poll_signal,social_signal")
    p.add_argument("--output-csv", default="data/backtest_features_30d.csv")
    p.add_argument("--report", default="reports/feature_pipeline.md")
    args = p.parse_args()

    rows: list[dict[str, str]] = []
    with open(args.price_csv, "r", encoding="utf-8") as f:
        r = csv.DictReader(f)
        needed = {"ts", "election_yes", "policy_yes"}
        if not needed.issubset(set(r.fieldnames or [])):
            raise ValueError("price csv must contain ts,election_yes,policy_yes")
        for row in r:
            rows.append(row)

    if not rows:
        raise ValueError("empty price csv")

    ts = [int(r["ts"]) for r in rows]
    pa = [float(r["election_yes"]) for r in rows]
    pb = [float(r["policy_yes"]) for r in rows]

    ra = returns(pa)
    rb = returns(pb)
    spread = [a - b for a, b in zip(pa, pb)]
    dspread = returns([x + 1.0 for x in spread])

    z_ra_short = rolling_z(ra, window=6)
    z_rb_long = rolling_z(rb, window=24)
    z_spread = rolling_z(dspread, window=12)

    ext = load_external_signals(args.external_signal_csv) if args.external_signal_csv else {}

    out_rows: list[list[object]] = []
    ext_hits = 0
    for i in range(len(rows)):
        t = ts[i]
        if t in ext:
            news, polls, social = ext[t]
            ext_hits += 1
        else:
            # Market-implied proxies when no external stream is available.
            news = clamp(0.60 * z_ra_short[i], -1.0, 1.0)
            polls = clamp(0.65 * z_rb_long[i], -1.0, 1.0)
            social = clamp(0.50 * z_spread[i], -1.0, 1.0)

        out_rows.append(
            [
                t,
                pa[i],
                pb[i],
                round(news, 6),
                round(polls, 6),
                round(social, 6),
            ]
        )

    with open(args.output_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ts", "election_yes", "policy_yes", "news_signal", "poll_signal", "social_signal"])
        w.writerows(out_rows)

    with open(args.report, "w", encoding="utf-8") as f:
        f.write("# Feature Pipeline\n\n")
        f.write(f"Generated UTC: {time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime())}\n\n")
        f.write(f"Input price csv: `{args.price_csv}`\n")
        f.write(f"Output feature csv: `{args.output_csv}`\n")
        f.write(f"Rows: {len(out_rows)}\n")
        f.write(f"External signal merge hits: {ext_hits}\n\n")
        if args.external_signal_csv:
            f.write(f"External signal csv: `{args.external_signal_csv}`\n")
        else:
            f.write("External signal csv: not provided (used market-implied proxies)\n")

    print(f"rows={len(out_rows)}")
    print(f"external_hits={ext_hits}")
    print(f"output={args.output_csv}")


if __name__ == "__main__":
    main()
