"""Run one backtest with config overrides — one-off exploration script."""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.runner import run

DATA = "data/QQQ_1m_2025-05-26_2026-05-26.csv"
BASE_CONFIG = "config/mtls_v1.yaml"

OVERRIDES = {
    "setup_parameters": {"min_consecutive_candles": 15, "breakout_source": "BOTH"},
    "risk_management": {"max_stoploss_pct": 100.0, "risk_reward_ratio": 1.0},
    "order_management": {"cancel_after_bars": 0},
    "costs": {"stop_loss_slippage_ticks": 0},  # zero out broker slippage
    "logging": {"level": "quiet"},
}


def deep_merge(base: dict, overrides: dict) -> dict:
    out = dict(base)
    for k, v in overrides.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def main() -> None:
    with open(BASE_CONFIG) as f:
        base = yaml.safe_load(f)
    cfg = deep_merge(base, OVERRIDES)
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, dir="runs") as tf:
        yaml.safe_dump(cfg, tf)
        tmp_path = tf.name
    run_dir = run(tmp_path, DATA)
    with open(run_dir / "summary.json") as f:
        summary = json.load(f)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
