# OpenClaw Polymarket 模拟盘验证项目

本项目用于研究和验证 AI 代理在预测市场的自动化交易策略，仅做模拟盘。

## 支持的数据模式

- `synthetic`：系统生成的合成数据（用于快速验证）
- `csv`：真实历史价格 CSV（推荐你后续用 Polymarket 导出/抓取的数据）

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

CSV 头必须包含：

- `ts`：时间索引（整数）
- `election_yes`：盘口价格（0 到 1）
- `policy_yes`：盘口价格（0 到 1）

示例见：`sample_prices.csv`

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

查看运行：

```bash
cd /home/zcf/openclaw_sim
tail -f reports/live_stdout.log
```

结构化指标日志（JSONL）：

```bash
cd /home/zcf/openclaw_sim
tail -f reports/live_paper.log
```

## 免责声明

- 本项目不构成投资建议。
- 模拟回测不代表真实收益表现。
