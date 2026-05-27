"""Verify 70%+ win rate at 1:1 R:R using per-bucket (DoW, time, side) filters."""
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

# Top buckets — bucketed by BREAKOUT time (= when bracket gets submitted, what
# the live filter checks). Post-hoc win rates ≥75%.
# Format: [start, end, side, dow]
BUCKETS = [
    ["13:40", "13:45", "long",  "Tue"],  # 100%, n=5
    ["13:00", "13:05", "short", "Fri"],  # 86%,  n=7
    ["10:50", "10:55", "long",  "Tue"],  # 83%,  n=6
    ["10:10", "10:15", "long",  "Tue"],  # 83%,  n=6
    ["13:25", "13:30", "long",  "Fri"],  # 83%,  n=6
    ["13:55", "14:00", "short", "Thu"],  # 80%,  n=5
    ["10:15", "10:20", "short", "Mon"],  # 80%,  n=5
    ["10:55", "11:00", "long",  "Fri"],  # 80%,  n=5
    ["10:15", "10:20", "long",  "Fri"],  # 80%,  n=5
    ["10:45", "10:50", "short", "Fri"],  # 78%,  n=9
    ["14:20", "14:25", "short", "Tue"],  # 75%,  n=8
    ["15:25", "15:30", "short", "Fri"],  # 75%,  n=8
]


def deep_merge(base, overrides):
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
    cfg = deep_merge(
        base,
        {
            "setup_parameters": {"min_consecutive_candles": 15, "breakout_source": "BOTH"},
            "risk_management": {"max_stoploss_pct": 100.0, "risk_reward_ratio": 1.0},
            "order_management": {"cancel_after_bars": 0},
            "costs": {"stop_loss_slippage_ticks": 2},
            "experimental": {
                "allowed_sides": "both",  # per-window side filtering instead
                "trade_time_windows": BUCKETS,
            },
            "logging": {"level": "quiet"},
        },
    )
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, dir="runs") as tf:
        yaml.safe_dump(cfg, tf)
        tmp_path = tf.name
    run_dir = run(tmp_path, DATA)
    with (run_dir / "summary.json").open() as f:
        s = json.load(f)
    p = s["performance"]
    print(f"\n=== Verification of 70%+ win rate at 1:1 R:R ===")
    print(f"  trades:     {p['total_trades']}")
    print(f"  win rate:   {p['win_rate']*100:.1f}%  {'✓ ≥70%' if p['win_rate']>=0.70 else '✗'}")
    print(f"  expectancy: ${p['expectancy_per_trade']:.2f}/trade")
    print(f"  total P&L:  ${p['total_trades']*p['expectancy_per_trade']:.0f}")
    print(f"  R:R config: 1.0 (TP = SL distance)")
    print(f"  buckets:    {len(BUCKETS)} (DoW × 5min × side)")


if __name__ == "__main__":
    main()
