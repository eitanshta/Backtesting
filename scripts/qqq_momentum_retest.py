"""Re-run all our best QQQ 5m configs in MOMENTUM mode (reverse_signals=true).

Previously all optimization was done in REVERSION mode. The NQ validation showed
the user's actual strategy is MOMENTUM. So all previous results need to be
re-evaluated.
"""
from __future__ import annotations

import csv
import json
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.runner import run

DATA = "data/QQQ_5m_2025-05-26_2026-05-26.csv"
BASE_CONFIG = "config/mtls_v1.yaml"


def deep_merge(base, overrides):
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
        yaml.safe_dump(cfg, tf); tmp = tf.name
    print(f"\n=== {label} ===")
    run_dir = run(tmp, DATA, output_base="runs/qqq_mom")
    with (run_dir / "summary.json").open() as f:
        s = json.load(f)
    with (run_dir / "trades.csv").open() as f:
        total_pnl = sum(float(row["pnl_dollars"] or 0) for row in csv.DictReader(f))
    return label, s, total_pnl


def main() -> None:
    log = {"logging": {"level": "quiet"}}
    momentum = {"experimental": {"reverse_signals": True}}

    trials = [
        # Reversion (old) baselines for comparison
        ("REVERSION baseline", log),
        ("REVERSION VOL 1.5×", deep_merge(log, {
            "indicators": {"volume_filter_enabled": True, "volume_multiplier": 1.5},
        })),
        ("REVERSION VOL 1.5× + R:R=0.5", deep_merge(log, {
            "indicators": {"volume_filter_enabled": True, "volume_multiplier": 1.5},
            "risk_management": {"risk_reward_ratio": 0.5},
        })),
        # Momentum (new) variants
        ("MOMENTUM baseline", deep_merge(log, momentum)),
        ("MOMENTUM R:R=0.5", deep_merge(log, deep_merge(momentum, {
            "risk_management": {"risk_reward_ratio": 0.5},
        }))),
        ("MOMENTUM R:R=2.0", deep_merge(log, deep_merge(momentum, {
            "risk_management": {"risk_reward_ratio": 2.0},
        }))),
        ("MOMENTUM + VOL 1.5×", deep_merge(log, deep_merge(momentum, {
            "indicators": {"volume_filter_enabled": True, "volume_multiplier": 1.5},
        }))),
        ("MOMENTUM + VOL 1.5× + R:R=0.5", deep_merge(log, deep_merge(momentum, {
            "indicators": {"volume_filter_enabled": True, "volume_multiplier": 1.5},
            "risk_management": {"risk_reward_ratio": 0.5},
        }))),
        ("MOMENTUM + VOL 1.5× + R:R=2.0", deep_merge(log, deep_merge(momentum, {
            "indicators": {"volume_filter_enabled": True, "volume_multiplier": 1.5},
            "risk_management": {"risk_reward_ratio": 2.0},
        }))),
        ("MOMENTUM + VOL + RSI + R:R=0.5", deep_merge(log, deep_merge(momentum, {
            "indicators": {"volume_filter_enabled": True, "volume_multiplier": 1.5,
                            "rsi_filter_enabled": True, "rsi_long_max": 45.0, "rsi_short_min": 55.0},
            "risk_management": {"risk_reward_ratio": 0.5},
        }))),
        # Momentum tends to work better with WIDER TP (winners run further in trend)
        ("MOMENTUM + VOL + R:R=1.5 (trend-fit TP)", deep_merge(log, deep_merge(momentum, {
            "indicators": {"volume_filter_enabled": True, "volume_multiplier": 1.5},
            "risk_management": {"risk_reward_ratio": 1.5},
        }))),
        ("MOMENTUM + VOL + R:R=3.0", deep_merge(log, deep_merge(momentum, {
            "indicators": {"volume_filter_enabled": True, "volume_multiplier": 1.5},
            "risk_management": {"risk_reward_ratio": 3.0},
        }))),
    ]

    results = []
    for label, overrides in trials:
        results.append(trial(label, overrides))

    print(f"\n{'=' * 100}")
    print(f"{'Config':<46} | {'trades':>6} | {'wins':>5} | {'win%':>6} | "
          f"{'expect':>7} | {'totalP&L':>10} | {'return':>7} | {'PF':>5}")
    print("-" * 100)
    for label, s, total in results:
        p = s["performance"]
        n_wins = int(round(p["win_rate"] * p["total_trades"]))
        ret_pct = total / 100000 * 100
        pf = p["profit_factor"] if p["profit_factor"] is not None else float("inf")
        marker = " ★" if total > 931 else ""  # 931 was old best
        print(f"{label:<46} | {p['total_trades']:>6} | {n_wins:>5} | "
              f"{p['win_rate']*100:>5.1f}% | {p['expectancy_per_trade']:>7.2f} | "
              f"${total:>9.0f} | {ret_pct:>6.2f}%{marker} | {pf:>5.2f}")
    print("=" * 100)


if __name__ == "__main__":
    main()
