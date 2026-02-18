import tempfile
import unittest

from openclaw_sim.config import SimConfig
from openclaw_sim.live.runner import LivePaperConfig, LivePaperRunner


class FakeFeed:
    def __init__(self) -> None:
        self.calls = 0

    def fetch_mid_price(self, token_id: str) -> float:
        self.calls += 1
        if "A" in token_id:
            return 0.52
        return 0.47


class LiveRunnerTest(unittest.TestCase):
    def test_run_once_emits_and_persists(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cfg = LivePaperConfig(
                market_a_token="tokenA",
                market_b_token="tokenB",
                interval_sec=1,
                state_path=f"{td}/state.json",
                log_path=f"{td}/live.log",
                max_runtime_min=1,
            )
            runner = LivePaperRunner(sim_cfg=SimConfig(), live_cfg=cfg, feed_client=FakeFeed())
            runner.run_once(ts=1_700_000_000)

            self.assertGreaterEqual(len(runner.state.portfolio.equity_curve), 2)
            self.assertTrue(runner.state.heartbeat_ok)
            with open(cfg.log_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
            self.assertGreaterEqual(len(lines), 1)


if __name__ == "__main__":
    unittest.main()
