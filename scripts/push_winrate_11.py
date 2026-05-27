"""Push win rate at fixed R:R=1.0 via deeper N + narrower time windows."""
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


def trial(label, overrides):
    with open(BASE_CONFIG) as f:
        base = yaml.safe_load(f)
    cfg = deep_merge(base, overrides)
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, dir="runs") as tf:
        yaml.safe_dump(cfg, tf)
        tmp_path = tf.name
    print(f"\n=== {label} ===")
    run_dir = run(tmp_path, DATA, output_base="runs/push_wr")
    with open(run_dir / "summary.json") as f:
        s = json.load(f)
    return label, s


def main() -> None:
    base = {
        "risk_management": {"max_stoploss_pct": 100.0, "risk_reward_ratio": 1.0},
        "order_management": {"cancel_after_bars": 0},
        "costs": {"stop_loss_slippage_ticks": 2},
        "logging": {"level": "quiet"},
    }

    trials = []
    # Deeper N at the standout sub-window 11:30-11:45
    for n in [10, 15, 20, 30, 50]:
        trials.append(
            (
                f"N={n}, LONG-only, 11:30-11:45",
                deep_merge(
                    base,
                    {
                        "setup_parameters": {"min_consecutive_candles": n, "breakout_source": "BOTH"},
                        "experimental": {
                            "allowed_sides": "long_only",
                            "trade_time_windows": [["11:30", "11:45"]],
                        },
                    },
                ),
            )
        )

    # Narrower windows inside 11:30-11:45 at N=15
    for windows, name in [
        ([["11:30", "11:35"]], "11:30-11:35"),
        ([["11:35", "11:40"]], "11:35-11:40"),
        ([["11:40", "11:45"]], "11:40-11:45"),
        ([["11:30", "11:40"]], "11:30-11:40"),
        ([["11:35", "11:45"]], "11:35-11:45"),
    ]:
        trials.append(
            (
                f"N=15, LONG-only, {name}",
                deep_merge(
                    base,
                    {
                        "setup_parameters": {"min_consecutive_candles": 15, "breakout_source": "BOTH"},
                        "experimental": {
                            "allowed_sides": "long_only",
                            "trade_time_windows": windows,
                        },
                    },
                ),
            )
        )

    # Search other 15-min slots in the day for sweet spots
    morning_slots = [
        ([["10:00", "10:15"]], "10:00-10:15"),
        ([["10:15", "10:30"]], "10:15-10:30"),
        ([["10:30", "10:45"]], "10:30-10:45"),
        ([["13:15", "13:30"]], "13:15-13:30"),
        ([["13:30", "13:45"]], "13:30-13:45"),
        ([["14:00", "14:15"]], "14:00-14:15"),
    ]
    for windows, name in morning_slots:
        trials.append(
            (
                f"N=15, LONG, {name}",
                deep_merge(
                    base,
                    {
                        "setup_parameters": {"min_consecutive_candles": 15, "breakout_source": "BOTH"},
                        "experimental": {
                            "allowed_sides": "long_only",
                            "trade_time_windows": windows,
                        },
                    },
                ),
            )
        )

    results = []
    for label, overrides in trials:
        results.append(trial(label, overrides))

    print(f"\n{'=' * 80}")
    print(f"{'Config':<48} | {'trades':>6} | {'win%':>6} | {'expect':>7}")
    print("-" * 80)
    for label, s in results:
        p = s["performance"]
        hit = " ✓70%" if p["win_rate"] >= 0.70 else ""
        print(
            f"{label:<48} | {p['total_trades']:>6} | "
            f"{p['win_rate']*100:>5.1f}%{hit} | {p['expectancy_per_trade']:>7.2f}"
        )
    print("=" * 80)


if __name__ == "__main__":
    main()
