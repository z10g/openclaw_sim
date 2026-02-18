# OpenClaw Polymarket Paper-Trading Validation

This project is for researching and validating AI-agent automation strategies in prediction markets, paper-trading only.

## Supported Data Modes

- `synthetic`: system-generated synthetic data for quick validation.
- `csv`: real historical price CSVs (recommended to use exported/fetched Polymarket data).

## Quick Start

```bash
cd /home/zcf/openclaw_sim
PYTHONPATH=src python3 -m openclaw_sim.main --mode backtest --data-source synthetic --days 7 --seed 42
```

## Backtest with Real Historical CSV

```bash
cd /home/zcf/openclaw_sim
PYTHONPATH=src python3 -m openclaw_sim.main --mode backtest --data-source csv --csv-path sample_prices.csv --seed 42
```

CSV must include at least the following headers:

- `ts`: time index (integer)
- `election_yes`: market price (0 to 1)
- `policy_yes`: market price (0 to 1)

Example file: `sample_prices.csv`

## Live Paper Trading (Background Daemon)

Paper positions and PnL only. No real-money orders are sent.

```bash
cd /home/zcf/openclaw_sim
PYTHONPATH=src nohup python3 -m openclaw_sim.main \
  --mode live-paper \
  --interval-sec 300 \
  --log-path reports/live_paper.log \
  --state-path data/live_state.json \
  > reports/live_stdout.log 2>&1 &
```

Watch stdout log:

```bash
cd /home/zcf/openclaw_sim
tail -f reports/live_stdout.log
```

Watch structured metrics log (JSONL):

```bash
cd /home/zcf/openclaw_sim
tail -f reports/live_paper.log
```

## One-Click Pipeline

Run market scoring, pair selection, feature generation, parameter optimization, and final backtest:

```bash
cd /home/zcf/openclaw_sim
./scripts/run_full_pipeline.sh
```

## Disclaimer

- This project is not investment advice.
- Simulated backtest results do not guarantee real-world performance.

---

# OpenClaw Polymarket 模拟盘验证项目

本项目用于研究与验证 AI 代理在预测市场中的自动化交易策略，仅用于模拟盘。

## 支持的数据模式

- `synthetic`：系统生成的合成数据（用于快速验证）。
- `csv`：真实历史价格 CSV（推荐后续用 Polymarket 导出/抓取的数据）。

## 快速开始

```bash
cd /home/zcf/openclaw_sim
PYTHONPATH=src python3 -m openclaw_sim.main --mode backtest --data-source synthetic --days 7 --seed 42
```

## 使用真实历史 CSV 回测

```bash
cd /home/zcf/openclaw_sim
PYTHONPATH=src python3 -m openclaw_sim.main --mode backtest --data-source csv --csv-path sample_prices.csv --seed 42
```

CSV 至少需要以下字段：

- `ts`：时间索引（整数）
- `election_yes`：盘口价格（0 到 1）
- `policy_yes`：盘口价格（0 到 1）

示例文件：`sample_prices.csv`

## 实时纸面交易（后台常驻）

仅做模拟持仓与收益计算，不会下真钱。

```bash
cd /home/zcf/openclaw_sim
PYTHONPATH=src nohup python3 -m openclaw_sim.main \
  --mode live-paper \
  --interval-sec 300 \
  --log-path reports/live_paper.log \
  --state-path data/live_state.json \
  > reports/live_stdout.log 2>&1 &
```

查看控制台输出：

```bash
cd /home/zcf/openclaw_sim
tail -f reports/live_stdout.log
```

查看结构化指标日志（JSONL）：

```bash
cd /home/zcf/openclaw_sim
tail -f reports/live_paper.log
```

## 一键流水线

运行市场筛选、组合评估、特征生成、参数优化与最终回测：

```bash
cd /home/zcf/openclaw_sim
./scripts/run_full_pipeline.sh
```

## 免责声明

- 本项目不构成投资建议。
- 模拟回测不代表真实收益表现。
