from __future__ import annotations

import argparse
import csv


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def safe_float(x: str | None, default: float = 0.0) -> float:
    if x is None or x == "":
        return default
    try:
        return float(x)
    except ValueError:
        return default


def load_external(path: str) -> list[tuple[int, float, float, float]]:
    rows: list[tuple[int, float, float, float]] = []
    with open(path, "r", encoding="utf-8") as f:
        r = csv.DictReader(f)
        needed = {"ts", "news_signal", "poll_signal", "social_signal"}
        if not needed.issubset(set(r.fieldnames or [])):
            raise ValueError("external csv must contain ts,news_signal,poll_signal,social_signal")
        for row in r:
            rows.append(
                (
                    int(row["ts"]),
                    clamp(safe_float(row.get("news_signal")), -1.0, 1.0),
                    clamp(safe_float(row.get("poll_signal")), -1.0, 1.0),
                    clamp(safe_float(row.get("social_signal")), -1.0, 1.0),
                )
            )
    rows.sort(key=lambda x: x[0])
    return rows


def main() -> None:
    p = argparse.ArgumentParser(description="Merge price csv with external signals by timestamp")
    p.add_argument("--price-csv", required=True)
    p.add_argument("--external-csv", required=True)
    p.add_argument("--output-csv", required=True)
    args = p.parse_args()

    ext = load_external(args.external_csv)
    if not ext:
        raise ValueError("external csv empty")

    with open(args.price_csv, "r", encoding="utf-8") as f:
        price_rows = list(csv.DictReader(f))

    needed = {"ts", "election_yes", "policy_yes"}
    if not needed.issubset(set(price_rows[0].keys() if price_rows else [])):
        raise ValueError("price csv must contain ts,election_yes,policy_yes")

    out_rows: list[list[object]] = []
    i = 0
    last = ext[0]
    hits = 0

    for row in price_rows:
        ts = int(row["ts"])
        while i < len(ext) and ext[i][0] <= ts:
            last = ext[i]
            i += 1
        if last[0] <= ts:
            hits += 1
        out_rows.append(
            [
                ts,
                float(row["election_yes"]),
                float(row["policy_yes"]),
                last[1],
                last[2],
                last[3],
            ]
        )

    with open(args.output_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ts", "election_yes", "policy_yes", "news_signal", "poll_signal", "social_signal"])
        w.writerows(out_rows)

    print(f"rows={len(out_rows)}")
    print(f"mapped_rows={hits}")
    print(f"output={args.output_csv}")


if __name__ == "__main__":
    main()
