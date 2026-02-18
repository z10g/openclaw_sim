# TSCV Regularized Optimization

Input: `data/backtest_external_merged_30d.csv`
Folds: 3

## Best Robust Params
- news_w: 0.8
- poll_w: 0.6
- social_w: 0.5
- ema_alpha: 0.35
- robust_score: 5.3997

## Final 70/30 Holdout
Train rows: 503 | Test rows: 217
Train return: 13.14% | Train maxDD: 10.15%
Test return: 3.81% | Test maxDD: 13.52%
Test Sharpe-like: 0.35 | Test trades: 56
