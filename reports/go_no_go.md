# Go / No-Go (Current Iteration)

Date (UTC): 2026-02-18
Dataset: `data/backtest_input_bestpair_30d.csv` (30d, hourly)
Best pair:
- Will the U.S. collect less than $100b in revenue in 2025?
- Will Trump deport less than 250,000?

## Parameter Search Winner
- max_trade_notional: 110000
- stop_loss_pct: 0.10
- max_position_notional: 450000

## Walk-forward Check
- 7d: return -2.23%, max drawdown 10.03%
- 14d: return -15.06%, max drawdown 20.21%
- 30d: return +6.02%, max drawdown 17.08%

## Decision
- **No-Go** for paper-live at this stage.

## Why
- Performance is not stable across windows (7d/14d negative).
- Drawdown remains high relative to return consistency.

## Next Actions
1. Add regime filter (trade only when spread-zscore and volatility conditions both valid).
2. Add explicit no-trade zone around event-gap spikes and low-liquidity intervals.
3. Re-run pair ranking with transaction-cost stress (+50% spread, +50% impact).
