"""Combine filters + low R:R to maximize win rate. Goal: 80%."""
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


def deep_merge(base: dict, overrides: dict) -> dict:
    out = dict(base)
    for k, v in overrides.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def trial(label: str, overrides: dict) -> tuple[str, dict]:
    with open(BASE_CONFIG) as f:
        base = yaml.safe_load(f)
    cfg = deep_merge(base, overrides)
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, dir="runs") as tf:
        yaml.safe_dump(cfg, tf)
        tmp_path = tf.name
    print(f"\n=== {label} ===")
    run_dir = run(tmp_path, DATA, output_base="runs/combo")
    with open(run_dir / "summary.json") as f:
        s = json.load(f)
    return label, s


def main() -> None:
    results = []
    base_overrides = {
        "setup_parameters": {"min_consecutive_candles": 15, "breakout_source": "BOTH"},
        "risk_management": {"max_stoploss_pct": 100.0},
        "order_management": {"cancel_after_bars": 0},
        "costs": {"stop_loss_slippage_ticks": 2},
        "logging": {"level": "quiet"},
    }

    # Try several combinations
    trials = [
        (
            "LONG-only + 11:30/15:00 windows, R:R=0.10",
            deep_merge(
                base_overrides,
                {
                    "risk_management": {"risk_reward_ratio": 0.10},
                    "experimental": {
                        "allowed_sides": "long_only",
                        "trade_time_windows": [["11:30", "12:00"], ["15:00", "15:30"]],
                    },
                },
            ),
        ),
        (
            "LONG-only + 11:30/15:00 + R:R=0.25",
            deep_merge(
                base_overrides,
                {
                    "risk_management": {"risk_reward_ratio": 0.25},
                    "experimental": {
                        "allowed_sides": "long_only",
                        "trade_time_windows": [["11:30", "12:00"], ["15:00", "15:30"]],
                    },
                },
            ),
        ),
        (
            "LONG-only + 11:30/15:00 + R:R=0.10 + bigger haircut (3 ticks)",
            deep_merge(
                base_overrides,
                {
                    "risk_management": {"risk_reward_ratio": 0.10},
                    "costs": {"limit_fill_haircut_ticks": 3, "stop_loss_slippage_ticks": 2},
                    "experimental": {
                        "allowed_sides": "long_only",
                        "trade_time_windows": [["11:30", "12:00"], ["15:00", "15:30"]],
                    },
                },
            ),
        ),
        (
            "LONG-only all hours + R:R=0.10",
            deep_merge(
                base_overrides,
                {
                    "risk_management": {"risk_reward_ratio": 0.10},
                    "experimental": {"allowed_sides": "long_only"},
                },
            ),
        ),
        (
            "LONG-only all hours + R:R=0.05",
            deep_merge(
                base_overrides,
                {
                    "risk_management": {"risk_reward_ratio": 0.05},
                    "experimental": {"allowed_sides": "long_only"},
                },
            ),
        ),
        (
            "N=20, LONG-only, R:R=0.10",
            deep_merge(
                base_overrides,
                {
                    "setup_parameters": {"min_consecutive_candles": 20, "breakout_source": "BOTH"},
                    "risk_management": {"risk_reward_ratio": 0.10},
                    "experimental": {"allowed_sides": "long_only"},
                },
            ),
        ),
    ]

    for label, overrides in trials:
        results.append(trial(label, overrides))

    print(f"\n{'=' * 90}")
    print(f"{'Config':<55} | {'trades':>6} | {'win%':>6} | {'expect':>7}")
    print("-" * 90)
    for label, s in results:
        p = s["performance"]
        hit = " ✓80%" if p["win_rate"] >= 0.80 else ""
        print(f"{label:<55} | {p['total_trades']:>6} | "
              f"{p['win_rate'] * 100:>5.1f}%{hit} | {p['expectancy_per_trade']:>7.2f}")
    print("=" * 90)


if __name__ == "__main__":
    main()
