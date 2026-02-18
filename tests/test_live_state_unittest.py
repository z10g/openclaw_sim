import tempfile
import unittest

from openclaw_sim.live.state import RuntimeState, load_state, save_state
from openclaw_sim.models import Portfolio, Position


class LiveStateTest(unittest.TestCase):
    def test_state_roundtrip(self) -> None:
        portfolio = Portfolio(
            cash=12345.67,
            positions={"election_yes": Position("election_yes", quantity=100.0, avg_price=0.42)},
            equity_curve=[10000.0, 10100.0],
            trade_count=9,
        )
        state = RuntimeState(
            started_ts=100,
            last_ts=200,
            portfolio=portfolio,
            last_prices={"election_yes": 0.44},
            heartbeat_ok=True,
            error_count=2,
        )

        with tempfile.TemporaryDirectory() as td:
            path = f"{td}/state.json"
            save_state(path, state)
            loaded = load_state(path)
            self.assertIsNotNone(loaded)
            assert loaded is not None
            self.assertAlmostEqual(loaded.portfolio.cash, 12345.67)
            self.assertEqual(loaded.portfolio.trade_count, 9)
            self.assertIn("election_yes", loaded.portfolio.positions)
            self.assertEqual(loaded.last_ts, 200)
            self.assertEqual(loaded.error_count, 2)


if __name__ == "__main__":
    unittest.main()
