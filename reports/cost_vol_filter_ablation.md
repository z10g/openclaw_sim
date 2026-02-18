# Cost/Vol Filter Ablation

## Baseline (after strategy update)
- OOS holdout return: -2.86%
- OOS holdout maxDD: 11.80%
- TSCV robust score: 8.2146

## Added cost+vol filters
- OOS holdout return: -5.30%
- OOS holdout maxDD: 10.84%
- TSCV robust score: -1.0039

## Read
- Filters reduced risk slightly but cut good trades too aggressively.
- Generalization got worse; this variant should not replace baseline.
