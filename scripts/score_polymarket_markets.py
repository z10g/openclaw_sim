from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import time
from dataclasses import dataclass
from typing import Iterable

import requests

GAMMA_URL = "https://gamma-api.polymarket.com/markets"
CLOB_MID = "https://clob.polymarket.com/midpoint"
CLOB_BOOK = "https://clob.polymarket.com/book"
CLOB_HISTORY = "https://clob.polymarket.com/prices-history"

STOPWORDS = {
    "will",
    "the",
    "a",
    "an",
    "in",
    "of",
    "to",
    "for",
    "before",
    "after",
    "by",
    "be",
    "is",
    "on",
    "or",
    "and",
    "with",
    "at",
    "than",
}

SIGNAL_KEYWORDS = {
    "macro": {"cpi", "gdp", "inflation", "fed", "rate", "revenue", "tariff", "jobs", "payroll"},
    "politics": {"trump", "election", "senate", "house", "prime", "minister", "deport", "policy"},
    "crypto": {"bitcoin", "btc", "eth", "sol", "etf", "crypto"},
    "events": {"gta", "christ", "ceasefire", "taiwan", "court", "guilty"},
}


@dataclass
class Candidate:
    question: str
    slug: str
    yes_token: str
    volume: float
    liquidity: float
    best_bid: float
    best_ask: float
    mid: float
    spread_bps: float
    impact_cost_bps: float
    points_30d: int
    density_ratio: float
    signal_score: float
    corr_score: float = 0.0
    total_score: float = 0.0


def _safe_float(v: object, default: float = 0.0) -> float:
    try:
        return float(v)  # type: ignore[arg-type]
    except Exception:
        return default


def _clip(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _norm_series(xs: list[float]) -> list[float]:
    if not xs:
        return []
    lo, hi = min(xs), max(xs)
    if hi <= lo:
        return [0.5 for _ in xs]
    return [(x - lo) / (hi - lo) for x in xs]


def _tokenize(text: str) -> set[str]:
    out: set[str] = set()
    buf = []
    for ch in text.lower():
        if ch.isalnum():
            buf.append(ch)
        elif buf:
            tok = "".join(buf)
            if tok not in STOPWORDS and len(tok) > 2:
                out.add(tok)
            buf = []
    if buf:
        tok = "".join(buf)
        if tok not in STOPWORDS and len(tok) > 2:
            out.add(tok)
    return out


def _signal_score(question: str) -> float:
    toks = _tokenize(question)
    if not toks:
        return 20.0
    score = 0.0
    for words in SIGNAL_KEYWORDS.values():
        overlap = len(toks & words)
        if overlap:
            score += min(25.0, overlap * 10.0)
    return _clip(score, 0.0, 100.0)


def _pearson(xs: list[float], ys: list[float]) -> float:
    if len(xs) < 10 or len(ys) < 10 or len(xs) != len(ys):
        return 0.0
    mx = statistics.fmean(xs)
    my = statistics.fmean(ys)
    xv = [x - mx for x in xs]
    yv = [y - my for y in ys]
    sx = math.sqrt(sum(a * a for a in xv))
    sy = math.sqrt(sum(b * b for b in yv))
    if sx == 0.0 or sy == 0.0:
        return 0.0
    return sum(a * b for a, b in zip(xv, yv)) / (sx * sy)


def fetch_json(session: requests.Session, url: str, params: dict[str, object] | None = None) -> object:
    resp = session.get(url, params=params, timeout=60)
    resp.raise_for_status()
    return resp.json()


def get_yes_token(m: dict[str, object]) -> str:
    outcomes_raw = m.get("outcomes")
    tokens_raw = m.get("clobTokenIds")
    outcomes = json.loads(outcomes_raw) if isinstance(outcomes_raw, str) else outcomes_raw
    tokens = json.loads(tokens_raw) if isinstance(tokens_raw, str) else tokens_raw
    if not isinstance(outcomes, list) or not isinstance(tokens, list):
        return ""
    if "Yes" not in outcomes:
        return ""
    idx = outcomes.index("Yes")
    if idx >= len(tokens):
        return ""
    return str(tokens[idx])


def book_stats(session: requests.Session, token: str) -> tuple[float, float, float, float, float]:
    mid_obj = fetch_json(session, CLOB_MID, {"token_id": token})
    mid = _safe_float(mid_obj.get("mid") if isinstance(mid_obj, dict) else 0.0)

    book = fetch_json(session, CLOB_BOOK, {"token_id": token})
    bids = book.get("bids", []) if isinstance(book, dict) else []
    asks = book.get("asks", []) if isinstance(book, dict) else []

    best_bid = max((_safe_float(b.get("price")) for b in bids), default=0.0)
    best_ask = min((_safe_float(a.get("price")) for a in asks if _safe_float(a.get("price")) > 0.0), default=0.0)

    if mid <= 0.0:
        mid = (best_bid + best_ask) / 2.0 if best_bid > 0 and best_ask > 0 else 0.0

    spread_bps = 10_000.0
    if best_bid > 0 and best_ask > 0 and mid > 0:
        spread_bps = ((best_ask - best_bid) / mid) * 10_000.0

    target_notional = 1000.0
    if asks:
        sorted_asks = sorted(((
            _safe_float(x.get("price")),
            _safe_float(x.get("size")),
        ) for x in asks), key=lambda z: z[0])
        rem = target_notional
        cost = 0.0
        for p, sz in sorted_asks:
            if p <= 0 or sz <= 0:
                continue
            max_notional = p * sz
            take = min(rem, max_notional)
            if take <= 0:
                continue
            cost += take
            rem -= take
            if rem <= 1e-9:
                break
        if rem > 1e-9:
            impact_bps = 10_000.0
        else:
            avg_fill = cost / target_notional
            impact_bps = abs(avg_fill - mid) / max(mid, 1e-9) * 10_000.0
    else:
        impact_bps = 10_000.0

    return best_bid, best_ask, mid, spread_bps, impact_bps


def fetch_history_30d(session: requests.Session, token: str, start_ts: int) -> list[tuple[int, float]]:
    payload = fetch_json(session, CLOB_HISTORY, {"market": token, "interval": "max"})
    hist = payload.get("history", []) if isinstance(payload, dict) else []
    rows: list[tuple[int, float]] = []
    for x in hist:
        t = int(x.get("t", 0))
        p = _safe_float(x.get("p"))
        if t >= start_ts and 0.0 <= p <= 1.0:
            rows.append((t, p))
    rows.sort(key=lambda z: z[0])
    return rows


def to_hourly_returns(history: list[tuple[int, float]], start_ts: int, end_ts: int) -> list[float]:
    if not history:
        return []
    step = 3600
    grid = list(range(start_ts, end_ts + 1, step))
    idx = 0
    last = None
    px: list[float] = []
    for t in grid:
        while idx < len(history) and history[idx][0] <= t:
            last = history[idx][1]
            idx += 1
        if last is not None:
            px.append(last)
    if len(px) < 24:
        return []
    out: list[float] = []
    for i in range(1, len(px)):
        prev = px[i - 1]
        cur = px[i]
        if prev <= 0:
            out.append(0.0)
        else:
            out.append((cur - prev) / prev)
    return out


def top_reasons(c: Candidate) -> str:
    reasons: list[str] = []
    if c.volume > 1_000_000:
        reasons.append("high_volume")
    if c.spread_bps < 120:
        reasons.append("tight_spread")
    if c.impact_cost_bps < 200:
        reasons.append("low_impact")
    if c.density_ratio > 0.70:
        reasons.append("dense_updates")
    if c.signal_score > 55:
        reasons.append("strong_external_signals")
    if c.corr_score > 60:
        reasons.append("high_cross_market_correlation")
    return ",".join(reasons) if reasons else "balanced_profile"


def write_csv(path: str, rows: Iterable[Candidate]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "rank",
                "question",
                "slug",
                "yes_token",
                "volume",
                "liquidity",
                "best_bid",
                "best_ask",
                "mid",
                "spread_bps",
                "impact_cost_bps",
                "points_30d",
                "density_ratio",
                "signal_score",
                "corr_score",
                "total_score",
                "reasons",
            ]
        )
        for i, c in enumerate(rows, start=1):
            w.writerow(
                [
                    i,
                    c.question,
                    c.slug,
                    c.yes_token,
                    f"{c.volume:.2f}",
                    f"{c.liquidity:.2f}",
                    f"{c.best_bid:.6f}",
                    f"{c.best_ask:.6f}",
                    f"{c.mid:.6f}",
                    f"{c.spread_bps:.2f}",
                    f"{c.impact_cost_bps:.2f}",
                    c.points_30d,
                    f"{c.density_ratio:.4f}",
                    f"{c.signal_score:.2f}",
                    f"{c.corr_score:.2f}",
                    f"{c.total_score:.2f}",
                    top_reasons(c),
                ]
            )


def write_markdown(path: str, rows: list[Candidate], generated_at: str) -> None:
    top = rows[:10]
    with open(path, "w", encoding="utf-8") as f:
        f.write("# Top Polymarket Markets (Scored)\n\n")
        f.write(f"Generated at (UTC): {generated_at}\n\n")
        f.write("Scoring weights: liquidity/volume 30%, update density 20%, spread+impact 20%, signal availability 15%, correlation 15%.\n\n")
        f.write("| Rank | Score | Question | Spread(bps) | Impact(bps) | 30d points | Reasons |\n")
        f.write("|---:|---:|---|---:|---:|---:|---|\n")
        for i, c in enumerate(top, start=1):
            f.write(
                f"| {i} | {c.total_score:.2f} | {c.question} | {c.spread_bps:.1f} | {c.impact_cost_bps:.1f} | {c.points_30d} | {top_reasons(c)} |\n"
            )


def main() -> None:
    parser = argparse.ArgumentParser(description="Score Polymarket markets for trading suitability")
    parser.add_argument("--limit", type=int, default=80, help="number of active markets to scan")
    parser.add_argument("--min-volume", type=float, default=50_000.0, help="minimum lifetime volume")
    parser.add_argument("--output-csv", default="data/market_scores.csv")
    parser.add_argument("--output-md", default="reports/top_markets.md")
    args = parser.parse_args()

    now = int(time.time())
    start_30d = now - 30 * 24 * 3600

    session = requests.Session()
    markets_obj = fetch_json(session, GAMMA_URL, {"limit": args.limit, "active": "true", "closed": "false"})
    if not isinstance(markets_obj, list):
        raise RuntimeError("Unexpected markets payload")

    raw_candidates: list[Candidate] = []
    returns_map: dict[str, list[float]] = {}

    for m in markets_obj:
        if not isinstance(m, dict):
            continue
        volume = _safe_float(m.get("volume"))
        if volume < args.min_volume:
            continue
        yes_token = get_yes_token(m)
        if not yes_token:
            continue

        question = str(m.get("question") or "")
        slug = str(m.get("slug") or "")
        liquidity = _safe_float(m.get("liquidity"))

        try:
            best_bid, best_ask, mid, spread_bps, impact_bps = book_stats(session, yes_token)
            hist = fetch_history_30d(session, yes_token, start_30d)
            if len(hist) < 48:
                continue
            density_ratio = _clip(len(hist) / (30 * 24), 0.0, 1.5)
            rets = to_hourly_returns(hist, start_30d, now)
            if len(rets) < 24:
                continue
        except Exception:
            continue

        c = Candidate(
            question=question,
            slug=slug,
            yes_token=yes_token,
            volume=volume,
            liquidity=liquidity,
            best_bid=best_bid,
            best_ask=best_ask,
            mid=mid,
            spread_bps=spread_bps,
            impact_cost_bps=impact_bps,
            points_30d=len(hist),
            density_ratio=density_ratio,
            signal_score=_signal_score(question),
        )
        raw_candidates.append(c)
        returns_map[yes_token] = rets

    if len(raw_candidates) < 5:
        raise RuntimeError("Too few candidates after filtering")

    refs = sorted(raw_candidates, key=lambda x: x.volume, reverse=True)[:10]
    for c in raw_candidates:
        r = returns_map.get(c.yes_token, [])
        corr_vals: list[float] = []
        for ref in refs:
            if ref.yes_token == c.yes_token:
                continue
            rr = returns_map.get(ref.yes_token, [])
            n = min(len(r), len(rr))
            if n < 24:
                continue
            corr_vals.append(abs(_pearson(r[-n:], rr[-n:])))
        c.corr_score = _clip((max(corr_vals) if corr_vals else 0.0) * 100.0, 0.0, 100.0)

    lv_vec = [math.log1p(c.liquidity) + math.log1p(c.volume) for c in raw_candidates]
    den_vec = [_clip(c.density_ratio / 1.0, 0.0, 1.0) for c in raw_candidates]
    exec_vec = [-(c.spread_bps + 0.6 * c.impact_cost_bps) for c in raw_candidates]
    sig_vec = [c.signal_score for c in raw_candidates]
    corr_vec = [c.corr_score for c in raw_candidates]

    lv_n = _norm_series(lv_vec)
    den_n = _norm_series(den_vec)
    exe_n = _norm_series(exec_vec)
    sig_n = _norm_series(sig_vec)
    cor_n = _norm_series(corr_vec)

    for i, c in enumerate(raw_candidates):
        c.total_score = (
            100.0
            * (
                0.30 * lv_n[i]
                + 0.20 * den_n[i]
                + 0.20 * exe_n[i]
                + 0.15 * sig_n[i]
                + 0.15 * cor_n[i]
            )
        )

    ranked = sorted(raw_candidates, key=lambda x: x.total_score, reverse=True)
    generated_at = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(now))

    write_csv(args.output_csv, ranked)
    write_markdown(args.output_md, ranked, generated_at)

    print(f"candidates_scored={len(ranked)}")
    print(f"output_csv={args.output_csv}")
    print(f"output_md={args.output_md}")
    for i, c in enumerate(ranked[:10], start=1):
        print(f"{i}. score={c.total_score:.2f} | vol={c.volume:.0f} | {c.question}")


if __name__ == "__main__":
    main()
