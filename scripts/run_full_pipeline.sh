#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
export PYTHONPATH=src

mkdir -p data reports

python3 scripts/score_polymarket_markets.py \
  --limit 30 \
  --min-volume 50000 \
  --output-csv data/market_scores.csv \
  --output-md reports/top_markets.md

python3 scripts/evaluate_pairs.py \
  --scores data/market_scores.csv \
  --top-n 12 \
  --out reports/pair_backtest_ranking_latest.csv

python3 scripts/materialize_top_pair.py \
  --pair-ranking reports/pair_backtest_ranking_latest.csv \
  --scores data/market_scores.csv \
  --output-csv data/backtest_input_top_pair_latest.csv \
  --output-md reports/top_pair_latest.md

python3 scripts/build_feature_table.py \
  --price-csv data/backtest_input_top_pair_latest.csv \
  --output-csv data/backtest_features_top_pair_latest.csv \
  --report reports/feature_pipeline_top_pair_latest.md

cp data/backtest_features_top_pair_latest.csv data/external_signals_top_pair_latest_demo.csv

python3 scripts/merge_external_signals.py \
  --price-csv data/backtest_input_top_pair_latest.csv \
  --external-csv data/external_signals_top_pair_latest_demo.csv \
  --output-csv data/backtest_external_merged_top_pair_latest.csv

python3 scripts/tscv_regularized.py \
  --input-csv data/backtest_external_merged_top_pair_latest.csv \
  --out-grid reports/tscv_grid_latest.csv \
  --out-report reports/tscv_report_latest.md

python3 scripts/weekly_walk_oos.py \
  --input-csv data/backtest_external_merged_top_pair_latest.csv \
  --output-csv reports/weekly_walk_oos_latest.csv \
  --output-md reports/weekly_walk_oos_latest.md

read -r NEWS_W POLL_W SOCIAL_W EMA_ALPHA < <(
python3 - << 'PY'
import csv
with open('reports/tscv_grid_latest.csv', encoding='utf-8') as f:
    r = next(csv.DictReader(f))
print(r['news_w'], r['poll_w'], r['social_w'], r['ema_alpha'])
PY
)

python3 scripts/apply_signal_weights.py \
  --input-csv data/backtest_external_merged_top_pair_latest.csv \
  --output-csv data/backtest_external_tscv_best_latest.csv \
  --news-w "$NEWS_W" \
  --poll-w "$POLL_W" \
  --social-w "$SOCIAL_W" \
  --ema-alpha "$EMA_ALPHA"

python3 -m openclaw_sim.main \
  --data-source csv \
  --csv-path data/backtest_external_tscv_best_latest.csv \
  --seed 42 | tee reports/pipeline_last_run.txt

echo "pipeline_done=1"
echo "best_weights=${NEWS_W},${POLL_W},${SOCIAL_W},${EMA_ALPHA}"
