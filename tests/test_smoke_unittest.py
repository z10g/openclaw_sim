import unittest

from openclaw_sim.engine.backtest import run_backtest


class BacktestSmokeTest(unittest.TestCase):
    def test_backtest_smoke(self) -> None:
        report = run_backtest(days=2, seed=7)
        self.assertGreater(report.final_equity, 0)
        self.assertGreater(report.trade_count, 0)
        self.assertGreater(report.total_return_pct, -100.0)
        self.assertLess(report.total_return_pct, 500.0)


if __name__ == "__main__":
    unittest.main()
