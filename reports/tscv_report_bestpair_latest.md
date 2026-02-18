# TSCV Regularized Optimization

Input: `data/backtest_external_merged_bestpair_latest.csv`
Folds: 3

## Best Robust Params
- news_w: 0.4
- poll_w: 0.6
- social_w: 0.3
- ema_alpha: 0.35
- robust_score: 8.3199

## Final 70/30 Holdout
Train rows: 503 | Test rows: 217
Train return: 31.96% | Train maxDD: 15.08%
Test return: 11.64% | Test maxDD: 7.00%
Test Sharpe-like: 0.87 | Test trades: 58
