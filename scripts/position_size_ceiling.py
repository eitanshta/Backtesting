"""Test position-size ceiling for the vol+RSI config."""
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
BASE_CONFIG = "config/mtls_volume_rsi.yaml"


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
        yaml.safe_dump(cfg, tf)
        tmp_path = tf.name
    print(f"\n=== {label} ===")
    run_dir = run(tmp_path, DATA, output_base="runs/sizes")
    with (run_dir / "summary.json").open() as f:
        s = json.load(f)
    with (run_dir / "trades.csv").open() as f:
        r = csv.DictReader(f)
        total_pnl = sum(float(row["pnl_dollars"] or 0) for row in r)
    return label, s, total_pnl


def main() -> None:
    base = {"logging": {"level": "quiet"}}
    trials = []
    # fixed_dollars at various sizes
    for size in [10_000, 25_000, 50_000, 75_000, 100_000]:
        trials.append((
            f"fixed_dollars ${size:,}",
            deep_merge(base, {"risk_management": {
                "sizing_mode": "fixed_dollars",
                "trade_size_dollars": size,
            }})
        ))
    # risk_pct compounding
    for pct in [0.1, 0.2, 0.5, 1.0, 2.0]:
        trials.append((
            f"risk_pct {pct}% (compounding)",
            deep_merge(base, {"risk_management": {
                "sizing_mode": "risk_pct",
                "risk_per_trade_pct": pct,
            }})
        ))

    results = []
    for label, overrides in trials:
        results.append(trial(label, overrides))

    print(f"\n{'=' * 95}")
    print(f"{'Config':<32} | {'trades':>6} | {'win%':>6} | {'totalP&L':>10} | {'return':>7} | {'maxDD':>9}")
    print("-" * 95)
    for label, s, total in results:
        p = s["performance"]
        ret_pct = total / 100000 * 100
        target_hit = " ✓15%" if ret_pct >= 15 else ""
        print(f"{label:<32} | {p['total_trades']:>6} | {p['win_rate']*100:>5.1f}% | "
              f"${total:>9.0f} | {ret_pct:>6.2f}%{target_hit} | ${p['max_drawdown_dollars']:>8.0f}")
    print("=" * 95)


if __name__ == "__main__":
    main()
