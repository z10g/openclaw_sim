# Out-of-Sample Validation

Input: `data/backtest_external_merged_30d.csv`
Train rows: 503 | Test rows: 217

## Best Weights (selected on train)
- news_w: 1.3
- poll_w: 0.4
- social_w: 0.3
- ema_alpha: 0.35

## Train Backtest
- return: 12.96%
- max_drawdown: 10.67%
- sharpe_like: 0.52
- trades: 98

## Test Backtest (OOS)
- return: -5.30%
- max_drawdown: 6.38%
- sharpe_like: -1.06
- trades: 38
