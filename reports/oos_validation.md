# Out-of-Sample Validation

Input: `data/backtest_external_merged_30d.csv`
Train rows: 503 | Test rows: 217

## Best Weights (selected on train)
- news_w: 0.4
- poll_w: 1.3
- social_w: 0.3
- ema_alpha: 0.35

## Train Backtest
- return: 16.12%
- max_drawdown: 16.91%
- sharpe_like: 0.47
- trades: 36

## Test Backtest (OOS)
- return: -7.04%
- max_drawdown: 10.51%
- sharpe_like: -0.20
- trades: 15
