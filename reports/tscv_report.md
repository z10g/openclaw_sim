# TSCV Regularized Optimization

Input: `data/backtest_external_merged_30d.csv`
Folds: 3

## Best Robust Params
- news_w: 0.4
- poll_w: 1.2
- social_w: 0.7
- ema_alpha: 0.35
- robust_score: -4.5135

## Final 70/30 Holdout
Train rows: 503 | Test rows: 217
Train return: 15.71% | Train maxDD: 16.97%
Test return: -7.04% | Test maxDD: 10.51%
Test Sharpe-like: -0.20 | Test trades: 15
