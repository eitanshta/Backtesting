"""Test position scaling on the 15m vol+RSI config."""
from __future__ import annotations

import csv
import json
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.runner import run

DATA = "data/QQQ_15m_2025-05-26_2026-05-26.csv"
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
    base["market_data"]["timeframe"] = "15m"
    cfg = deep_merge(base, overrides)
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, dir="runs") as tf:
        yaml.safe_dump(cfg, tf)
        tmp_path = tf.name
    print(f"\n=== {label} ===")
    run_dir = run(tmp_path, DATA, output_base="runs/15m_scale")
    with (run_dir / "summary.json").open() as f:
        s = json.load(f)
    with (run_dir / "trades.csv").open() as f:
        r = csv.DictReader(f)
        total_pnl = sum(float(row["pnl_dollars"] or 0) for row in r)
    return label, s, total_pnl


def main() -> None:
    indicators = {
        "indicators": {
            "volume_filter_enabled": True, "volume_multiplier": 1.5,
            "rsi_filter_enabled": True, "rsi_period": 14,
            "rsi_long_max": 45.0, "rsi_short_min": 55.0,
        },
        "logging": {"level": "quiet"},
    }

    trials = []
    for size in [10_000, 25_000, 50_000, 75_000, 100_000]:
        trials.append((
            f"size=${size:,}",
            deep_merge(indicators, {"risk_management": {
                "sizing_mode": "fixed_dollars", "trade_size_dollars": size,
            }})
        ))

    # Also try a less restrictive filter for more trades at scale
    for size in [25_000, 50_000, 100_000]:
        trials.append((
            f"size=${size:,}, VOL 1.5× alone",
            deep_merge({"logging": {"level": "quiet"}}, {
                "indicators": {"volume_filter_enabled": True, "volume_multiplier": 1.5},
                "risk_management": {"sizing_mode": "fixed_dollars", "trade_size_dollars": size},
            })
        ))

    # Baseline scaled (no filters)
    for size in [25_000, 50_000, 100_000]:
        trials.append((
            f"size=${size:,}, baseline (no filters)",
            deep_merge({"logging": {"level": "quiet"}}, {
                "risk_management": {"sizing_mode": "fixed_dollars", "trade_size_dollars": size},
            })
        ))

    results = []
    for label, overrides in trials:
        results.append(trial(label, overrides))

    print(f"\n{'=' * 100}")
    print(f"{'Config':<42} | {'trades':>6} | {'win%':>6} | {'totalP&L':>10} | {'return':>7} | {'maxDD':>10}")
    print("-" * 100)
    for label, s, total in results:
        p = s["performance"]
        ret_pct = total / 100000 * 100
        tag = " ✓15%" if ret_pct >= 15 else (" ✓5%" if ret_pct >= 5 else "")
        print(f"{label:<42} | {p['total_trades']:>6} | {p['win_rate']*100:>5.1f}% | "
              f"${total:>9.0f} | {ret_pct:>6.2f}%{tag} | ${p['max_drawdown_dollars']:>9.0f}")
    print("=" * 100)


if __name__ == "__main__":
    main()
