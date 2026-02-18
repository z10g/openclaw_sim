# Out-of-Sample Validation

Input: `data/backtest_external_merged_30d.csv`
Train rows: 503 | Test rows: 217

## Best Weights (selected on train)
- news_w: 0.4
- poll_w: 1.0
- social_w: 0.3
- ema_alpha: 0.35

## Train Backtest
- return: 20.57%
- max_drawdown: 8.51%
- sharpe_like: 0.74
- trades: 114

## Test Backtest (OOS)
- return: -10.12%
- max_drawdown: 11.15%
- sharpe_like: -1.25
- trades: 52
