# Out-of-Sample Validation

Input: `data/backtest_external_merged_30d.csv`
Train rows: 503 | Test rows: 217

## Best Weights (selected on train)
- news_w: 0.4
- poll_w: 0.7
- social_w: 1.0
- ema_alpha: 0.35

## Train Backtest
- return: 35.35%
- max_drawdown: 20.56%
- sharpe_like: 0.77
- trades: 100

## Test Backtest (OOS)
- return: -2.86%
- max_drawdown: 11.80%
- sharpe_like: 0.02
- trades: 47
