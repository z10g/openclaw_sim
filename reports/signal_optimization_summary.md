# Signal Optimization Summary

Date (UTC): 2026-02-18

## Pipeline Added
- Merge external signals into price table: `scripts/merge_external_signals.py`
- Calibrate signal weights with grid search: `scripts/calibrate_signal_weights.py`

## Best Weight Set (current dataset)
- news_w = 0.4
- poll_w = 1.3
- social_w = 0.3
- ema_alpha = 0.35

## Before vs After
- Before (uncalibrated features):
  - return: -9.17%
  - max drawdown: 21.81%
  - trades: 324
- After (calibrated features):
  - return: +5.07%
  - max drawdown: 14.05%
  - trades: 39

## Notes
- This run used `data/external_signals_demo.csv` (demo signals from existing feature stream).
- Replace with real external feeds to validate out-of-sample robustness.
