import json
import tempfile
import unittest

from openclaw_sim.live.reporter import LiveReporter, build_metrics
from openclaw_sim.live.state import RuntimeState
from openclaw_sim.models import Portfolio, Position


class LiveReporterTest(unittest.TestCase):
    def test_reporter_writes_jsonl(self) -> None:
        portfolio = Portfolio(
            cash=1000.0,
            positions={"election_yes": Position("election_yes", quantity=10.0, avg_price=0.5)},
            equity_curve=[1000.0, 1050.0, 1020.0],
            trade_count=3,
        )
        state = RuntimeState(
            started_ts=1,
            last_ts=2,
            portfolio=portfolio,
            last_prices={"election_yes": 0.51},
            heartbeat_ok=True,
            error_count=0,
        )

        with tempfile.TemporaryDirectory() as td:
            log_path = f"{td}/live.log"
            reporter = LiveReporter(log_path=log_path)
            metrics = build_metrics(ts=10, state=state, initial_cash=1000.0, day_start_equity=1000.0)
            reporter.emit(metrics)

            with open(log_path, "r", encoding="utf-8") as f:
                line = f.readline()
            payload = json.loads(line)
            self.assertIn("pnl_pct", payload)
            self.assertIn("max_drawdown_pct", payload)
            self.assertEqual(payload["trade_count_total"], 3)


if __name__ == "__main__":
    unittest.main()
