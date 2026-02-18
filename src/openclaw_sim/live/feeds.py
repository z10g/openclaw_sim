from __future__ import annotations

import time
from dataclasses import dataclass

import requests


@dataclass(frozen=True)
class BookSummary:
    best_bid: float
    best_ask: float
    spread_bps: float


class PolymarketFeedClient:
    def __init__(self, timeout_sec: float = 15.0) -> None:
        self.timeout_sec = timeout_sec
        self.session = requests.Session()

    def fetch_mid_price(self, token_id: str) -> float:
        url = "https://clob.polymarket.com/midpoint"
        resp = self.session.get(url, params={"token_id": token_id}, timeout=self.timeout_sec)
        resp.raise_for_status()
        data = resp.json()
        return float(data["mid"])

    def fetch_book_summary(self, token_id: str) -> BookSummary:
        url = "https://clob.polymarket.com/book"
        resp = self.session.get(url, params={"token_id": token_id}, timeout=self.timeout_sec)
        resp.raise_for_status()
        data = resp.json()
        bids = data.get("bids", [])
        asks = data.get("asks", [])

        best_bid = max((float(x["price"]) for x in bids), default=0.0)
        best_ask = min((float(x["price"]) for x in asks if float(x["price"]) > 0.0), default=0.0)

        if best_bid > 0.0 and best_ask > 0.0:
            mid = (best_bid + best_ask) / 2.0
            spread_bps = ((best_ask - best_bid) / mid) * 10_000.0 if mid > 0.0 else 0.0
        else:
            spread_bps = 0.0

        return BookSummary(best_bid=best_bid, best_ask=best_ask, spread_bps=spread_bps)


def with_retry(func, retries: int = 3, delays_sec: tuple[float, ...] = (1.0, 2.0, 4.0)):
    last_err: Exception | None = None
    for i in range(retries):
        try:
            return func()
        except Exception as err:  # noqa: BLE001
            last_err = err
            if i < len(delays_sec):
                time.sleep(delays_sec[i])
    if last_err is not None:
        raise last_err
    raise RuntimeError("retry wrapper failed without captured error")

