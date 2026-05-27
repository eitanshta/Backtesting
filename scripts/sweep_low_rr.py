"""Sweep low R:R values to push win rate higher.

Goal: find a config with >= 80% win rate.
"""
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
RR_VALUES = [1.0, 0.5, 0.25, 0.1, 0.05, 0.02]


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
    results = []
    for rr in RR_VALUES:
        cfg = deep_merge(
            base,
            {
                "setup_parameters": {"min_consecutive_candles": 15, "breakout_source": "BOTH"},
                "risk_management": {
                    "max_stoploss_pct": 100.0,
                    "risk_reward_ratio": rr,
                },
                "order_management": {"cancel_after_bars": 0},
                "costs": {"stop_loss_slippage_ticks": 2},
                "logging": {"level": "quiet"},
            },
        )
        with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, dir="runs") as tf:
            yaml.safe_dump(cfg, tf)
            tmp_path = tf.name
        print(f"\n=== R:R = {rr} ===")
        run_dir = run(tmp_path, DATA, output_base="runs/sweep_low_rr")
        with open(run_dir / "summary.json") as f:
            summary = json.load(f)
        results.append((rr, summary))

    print(f"\n{'=' * 80}")
    print(f"{'R:R':>6} | {'trades':>7} | {'win%':>6} | {'avgW':>6} | {'avgL':>7} | "
          f"{'expect':>8} | {'totalP&L':>10}")
    print("-" * 80)
    for rr, s in results:
        p = s["performance"]
        total = p["total_trades"] * p["expectancy_per_trade"]
        hit = " ✓" if p["win_rate"] >= 0.80 else ""
        print(
            f"{rr:>6.3f} | {p['total_trades']:>7} | {p['win_rate'] * 100:>5.1f}%{hit} | "
            f"{p['avg_win_dollars']:>6.2f} | {p['avg_loss_dollars']:>7.2f} | "
            f"{p['expectancy_per_trade']:>8.2f} | {total:>10.0f}"
        )
    print("=" * 80)


if __name__ == "__main__":
    main()
