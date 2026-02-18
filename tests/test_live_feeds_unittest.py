import unittest

from openclaw_sim.live.feeds import with_retry


class RetryTest(unittest.TestCase):
    def test_with_retry_succeeds_after_failures(self) -> None:
        calls = {"n": 0}

        def flaky() -> int:
            calls["n"] += 1
            if calls["n"] < 3:
                raise RuntimeError("boom")
            return 7

        out = with_retry(flaky, retries=3, delays_sec=(0.0, 0.0, 0.0))
        self.assertEqual(out, 7)
        self.assertEqual(calls["n"], 3)


if __name__ == "__main__":
    unittest.main()
