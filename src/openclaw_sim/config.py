from dataclasses import dataclass


@dataclass(frozen=True)
class SimConfig:
    initial_cash: float = 2_000_000.0
    fee_rate: float = 0.002
    max_position_notional: float = 350_000.0
    max_trade_notional: float = 85_000.0
    stop_loss_pct: float = 0.08
    cooldown_steps: int = 3
    latency_penalty_bps: float = 2.0
    noise_strength: float = 0.005
    pricing_lag: float = 0.18
    steps_per_day: int = 24 * 12  # 5-minute bars
