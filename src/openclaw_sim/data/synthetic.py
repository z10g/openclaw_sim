from __future__ import annotations

import math
import random

from openclaw_sim.models import SignalSnapshot


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


class SyntheticEventFeed:
    """Generate synthetic multi-source signals for prediction markets."""

    def __init__(self, seed: int) -> None:
        self.rng = random.Random(seed)

    def sample(self, ts: int) -> SignalSnapshot:
        base = math.sin(ts / 70.0) * 0.03 + math.cos(ts / 115.0) * 0.02
        jump = 0.0
        if self.rng.random() < 0.02:
            jump = self.rng.uniform(-0.08, 0.08)

        news = clamp(base + jump + self.rng.gauss(0.0, 0.02), -0.2, 0.2)
        polls = clamp(0.6 * base + self.rng.gauss(0.0, 0.012), -0.2, 0.2)
        social = clamp(0.4 * base + 0.6 * jump + self.rng.gauss(0.0, 0.03), -0.2, 0.2)

        return SignalSnapshot(ts=ts, news_signal=news, poll_signal=polls, social_signal=social)
