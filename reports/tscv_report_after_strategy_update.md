# TSCV Regularized Optimization

Input: `data/backtest_external_merged_30d.csv`
Folds: 3

## Best Robust Params
- news_w: 0.6
- poll_w: 0.6
- social_w: 0.9
- ema_alpha: 0.35
- robust_score: 8.2146

## Final 70/30 Holdout
Train rows: 503 | Test rows: 217
Train return: 35.10% | Train maxDD: 20.98%
Test return: -2.86% | Test maxDD: 11.80%
Test Sharpe-like: 0.02 | Test trades: 47
