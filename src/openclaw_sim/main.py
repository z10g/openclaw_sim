from __future__ import annotations

import argparse

from openclaw_sim.config import SimConfig
from openclaw_sim.engine.backtest import explain_report_for_beginner, run_backtest, run_backtest_from_csv
from openclaw_sim.live.runner import LivePaperConfig, LivePaperRunner

DEFAULT_MARKET_A_TOKEN = "56943889421369223313864561268386407584816988844238380390936659020238520433523"
DEFAULT_MARKET_B_TOKEN = "97449340182256366014320155718265676486703217567849039806162053075113517266910"


def main() -> None:
    parser = argparse.ArgumentParser(description="OpenClaw-style Polymarket simulation")
    parser.add_argument(
        "--mode",
        choices=["backtest", "live-paper"],
        default="backtest",
        help="run mode",
    )
    parser.add_argument(
        "--data-source",
        choices=["synthetic", "csv"],
        default="synthetic",
        help="backtest data source",
    )
    parser.add_argument("--csv-path", type=str, default="", help="CSV path when --data-source=csv")
    parser.add_argument("--days", type=int, default=7, help="simulation days")
    parser.add_argument("--seed", type=int, default=42, help="random seed")
    parser.add_argument("--interval-sec", type=int, default=300, help="live-paper reporting interval")
    parser.add_argument("--log-path", type=str, default="reports/live_paper.log", help="live-paper log file path")
    parser.add_argument("--state-path", type=str, default="data/live_state.json", help="live-paper state file path")
    parser.add_argument("--max-runtime-min", type=int, default=0, help="optional max runtime in minutes; 0 means infinite")
    parser.add_argument("--market-a-token", type=str, default=DEFAULT_MARKET_A_TOKEN, help="first token id for live-paper")
    parser.add_argument("--market-b-token", type=str, default=DEFAULT_MARKET_B_TOKEN, help="second token id for live-paper")
    args = parser.parse_args()

    if args.mode == "live-paper":
        runner = LivePaperRunner(
            sim_cfg=SimConfig(),
            live_cfg=LivePaperConfig(
                market_a_token=args.market_a_token,
                market_b_token=args.market_b_token,
                interval_sec=args.interval_sec,
                state_path=args.state_path,
                log_path=args.log_path,
                max_runtime_min=args.max_runtime_min,
            ),
        )
        runner.run_forever()
        return

    if args.data_source == "csv":
        if not args.csv_path:
            raise SystemExit("csv mode requires --csv-path")
        report = run_backtest_from_csv(csv_path=args.csv_path, seed=args.seed, cfg=SimConfig())
    else:
        report = run_backtest(days=args.days, seed=args.seed, cfg=SimConfig())

    print("=== OpenClaw Simulation Report ===")
    print(f"Data source:   {args.data_source}")
    print(f"Days: {args.days}")
    print(f"Seed: {args.seed}")
    print(f"Initial equity: ${report.initial_equity:,.2f}")
    print(f"Final equity:   ${report.final_equity:,.2f}")
    print(f"Total return:   {report.total_return_pct:.2f}%")
    print(f"Max drawdown:   {report.max_drawdown_pct:.2f}%")
    print(f"Sharpe-like:    {report.sharpe_like:.2f}")
    print(f"Trades:         {report.trade_count}")
    print()
    print("=== 小白解读 ===")
    for line in explain_report_for_beginner(report):
        print(f"- {line}")


if __name__ == "__main__":
    main()
