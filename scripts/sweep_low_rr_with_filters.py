"""Test lower R:R (0.25, 0.5, 0.75) combined with our best filters on all timeframes."""
from __future__ import annotations

import csv
import json
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.runner import run

BASE_CONFIG = "config/mtls_v1.yaml"


def deep_merge(base, overrides):
    out = dict(base)
    for k, v in overrides.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def trial(label, data_path, timeframe, overrides):
    with open(BASE_CONFIG) as f:
        base = yaml.safe_load(f)
    base["market_data"]["timeframe"] = timeframe
    cfg = deep_merge(base, overrides)
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, dir="runs") as tf:
        yaml.safe_dump(cfg, tf)
        tmp_path = tf.name
    print(f"\n=== {label} ===")
    run_dir = run(tmp_path, data_path, output_base=f"runs/low_rr_{timeframe}")
    with (run_dir / "summary.json").open() as f:
        s = json.load(f)
    with (run_dir / "trades.csv").open() as f:
        r = csv.DictReader(f)
        total_pnl = sum(float(row["pnl_dollars"] or 0) for row in r)
    return label, s, total_pnl


def main() -> None:
    timeframes = [
        ("1m", "data/QQQ_1m_2025-05-26_2026-05-26.csv",
         {"volume_filter_enabled": True, "volume_multiplier": 2.0,
          "rsi_filter_enabled": True, "rsi_long_max": 40.0, "rsi_short_min": 60.0}),
        ("5m", "data/QQQ_5m_2025-05-26_2026-05-26.csv",
         {"volume_filter_enabled": True, "volume_multiplier": 1.5}),
        ("5m+RSI", "data/QQQ_5m_2025-05-26_2026-05-26.csv",
         {"volume_filter_enabled": True, "volume_multiplier": 1.5,
          "rsi_filter_enabled": True, "rsi_long_max": 45.0, "rsi_short_min": 55.0}),
        ("15m+RSI", "data/QQQ_15m_2025-05-26_2026-05-26.csv",
         {"volume_filter_enabled": True, "volume_multiplier": 1.5,
          "rsi_filter_enabled": True, "rsi_long_max": 45.0, "rsi_short_min": 55.0}),
    ]

    rr_values = [1.0, 0.75, 0.5, 0.25]

    results = []
    for tf_label, data_path, indicators in timeframes:
        tf_str = data_path.split("_")[1]
        for rr in rr_values:
            label = f"{tf_label} R:R={rr}"
            results.append(trial(
                label, data_path, tf_str,
                {"indicators": indicators,
                 "risk_management": {"risk_reward_ratio": rr},
                 "logging": {"level": "quiet"}}
            ))

    print(f"\n{'=' * 100}")
    print(f"{'Config':<28} | {'trades':>6} | {'wins':>5} | {'win%':>6} | "
          f"{'expect':>7} | {'totalP&L':>10} | {'return':>7} | {'PF':>5}")
    print("-" * 100)
    for label, s, total in results:
        p = s["performance"]
        n_wins = int(round(p["win_rate"] * p["total_trades"]))
        ret_pct = total / 100000 * 100
        pf = p["profit_factor"] if p["profit_factor"] is not None else float("inf")
        print(f"{label:<28} | {p['total_trades']:>6} | {n_wins:>5} | "
              f"{p['win_rate']*100:>5.1f}% | {p['expectancy_per_trade']:>7.2f} | "
              f"${total:>9.0f} | {ret_pct:>6.2f}% | {pf:>5.2f}")
    print("=" * 100)


if __name__ == "__main__":
    main()
