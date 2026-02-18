# TSCV Regularized Optimization

Input: `data/backtest_external_merged_30d.csv`
Folds: 3

## Best Robust Params
- news_w: 0.6
- poll_w: 0.6
- social_w: 0.9
- ema_alpha: 0.35
- robust_score: -1.0039

## Final 70/30 Holdout
Train rows: 503 | Test rows: 217
Train return: 9.76% | Train maxDD: 8.77%
Test return: -11.51% | Test maxDD: 12.30%
Test Sharpe-like: -1.84 | Test trades: 42
