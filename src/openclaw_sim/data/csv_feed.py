from __future__ import annotations

import csv
from dataclasses import dataclass


@dataclass(frozen=True)
class CsvTick:
    ts: int
    election_price: float
    policy_price: float
    news_signal: float = 0.0
    poll_signal: float = 0.0
    social_signal: float = 0.0


def _safe_float(raw: str | None, default: float = 0.0) -> float:
    if raw is None or raw == "":
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def load_price_ticks(csv_path: str) -> list[CsvTick]:
    """Load market ticks from CSV.

    Required headers (minimum):
    - ts: integer time index
    - election_yes: price in [0,1]
    - policy_yes: price in [0,1]

    Optional headers:
    - news_signal: normalized in [-1,1]
    - poll_signal: normalized in [-1,1]
    - social_signal: normalized in [-1,1]
    """
    ticks: list[CsvTick] = []
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        required = {"ts", "election_yes", "policy_yes"}
        if not required.issubset(set(reader.fieldnames or [])):
            raise ValueError("CSV must contain headers: ts,election_yes,policy_yes")

        for row in reader:
            ts = int(row["ts"])
            election = float(row["election_yes"])
            policy = float(row["policy_yes"])
            if not (0.0 <= election <= 1.0 and 0.0 <= policy <= 1.0):
                continue
            news = _clamp(_safe_float(row.get("news_signal"), 0.0), -1.0, 1.0)
            polls = _clamp(_safe_float(row.get("poll_signal"), 0.0), -1.0, 1.0)
            social = _clamp(_safe_float(row.get("social_signal"), 0.0), -1.0, 1.0)
            ticks.append(
                CsvTick(
                    ts=ts,
                    election_price=election,
                    policy_price=policy,
                    news_signal=news,
                    poll_signal=polls,
                    social_signal=social,
                )
            )

    if not ticks:
        raise ValueError("No valid rows loaded from CSV")
    return ticks
