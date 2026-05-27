"""Wide SL + tight TP combinations to push win rate.

Hypothesis: when SL is very far away from entry, almost all trades exit via TP
(small win) or session_flatten. Win rate should approach 100% as SL → infinity.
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


def deep_merge(base: dict, overrides: dict) -> dict:
    out = dict(base)
    for k, v in overrides.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def trial(label: str, overrides: dict):
    with open(BASE_CONFIG) as f:
        base = yaml.safe_load(f)
    cfg = deep_merge(base, overrides)
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, dir="runs") as tf:
        yaml.safe_dump(cfg, tf)
        tmp_path = tf.name
    print(f"\n=== {label} ===")
    run_dir = run(tmp_path, DATA, output_base="runs/wide_sl")
    with open(run_dir / "summary.json") as f:
        s = json.load(f)
    return label, s


def main() -> None:
    base_overrides = {
        "setup_parameters": {"min_consecutive_candles": 15, "breakout_source": "BOTH"},
        "order_management": {"cancel_after_bars": 0},
        "costs": {"stop_loss_slippage_ticks": 2},
        "logging": {"level": "quiet"},
    }

    trials = []
    # Test wide SL buffer
    for buffer_ticks in [10, 30, 50, 100, 200]:
        for rr in [0.10, 0.05]:
            trials.append(
                (
                    f"buffer={buffer_ticks}t, R:R={rr}",
                    deep_merge(
                        base_overrides,
                        {
                            "risk_management": {
                                "max_stoploss_pct": 100.0,
                                "risk_reward_ratio": rr,
                                "stop_loss_buffer_ticks": buffer_ticks,
                            },
                            "experimental": {
                                "allowed_sides": "long_only",
                                "trade_time_windows": [["11:30", "12:00"], ["15:00", "15:30"]],
                            },
                        },
                    ),
                )
            )

    results = []
    for label, overrides in trials:
        results.append(trial(label, overrides))

    print(f"\n{'=' * 75}")
    print(f"{'Config':<28} | {'trades':>6} | {'win%':>6} | {'expect':>7} | {'totalP&L':>9}")
    print("-" * 75)
    for label, s in results:
        p = s["performance"]
        total = p["total_trades"] * p["expectancy_per_trade"]
        hit = " ✓80%" if p["win_rate"] >= 0.80 else ""
        print(
            f"{label:<28} | {p['total_trades']:>6} | "
            f"{p['win_rate'] * 100:>5.1f}%{hit} | {p['expectancy_per_trade']:>7.2f} | "
            f"{total:>9.0f}"
        )
    print("=" * 75)


if __name__ == "__main__":
    main()
