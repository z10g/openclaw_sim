# Strategy Update Comparison

## What changed
- Added low-frequency gate (minimum 2h between trade bursts)
- Added weak-regime filter (no trade on low-signal + low-zscore conditions)
- Added spread z-score pair-trading entry/exit
- Tightened directional trade thresholds

File changed:
- `src/openclaw_sim/strategy/agent.py`

## Before update
- OOS 70/30 test return: -7.04%
- OOS max drawdown: 10.51%
- OOS sharpe-like: -0.20
- OOS trades: 15

## After update
- OOS 70/30 test return: -2.86%
- OOS max drawdown: 11.80%
- OOS sharpe-like: 0.02
- OOS trades: 47

## Interpretation
- Out-of-sample loss narrowed significantly (from -7.04% to -2.86%).
- Strategy is closer to break-even but still not robustly profitable.
- Additional work should focus on signal quality and stronger no-trade filters in unstable regimes.
